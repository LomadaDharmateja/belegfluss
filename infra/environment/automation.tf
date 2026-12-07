# Invoices by email (M6a, ADR-0030, ADR-0031): Key Vault for two keys, and n8n as the app "automation".
#
# The secret values never pass through Terraform or git: scripts/azure/automation-secrets.ps1 writes them
# into the vault. Until the owner has run it, var.automation_enabled stays false: the vault and its role
# assignments exist, but nothing references a secret yet (a reference to a missing secret would stop the
# app's revision). Then the GitHub variable AUTOMATION_ENABLED=true turns on the app and the API's keys.

data "azurerm_client_config" "current" {}

data "azurerm_user_assigned_identity" "automation" {
  name                = "id-belegfluss-automation-${var.environment}"
  resource_group_name = "rg-belegfluss-shared"
}

# No network allowlist (AZU-0013): Container Apps on the consumption plan have no fixed outbound address
# and aren't a trusted service for the vault firewall. Every read needs an Entra token with a role below.
#trivy:ignore:AZU-0013
resource "azurerm_key_vault" "main" {
  name                       = "kv-belegfluss-${var.environment}-${var.name_suffix}"
  location                   = var.location
  resource_group_name        = data.azurerm_resource_group.environment.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true # Entra roles, no access policies
  soft_delete_retention_days = 7
  purge_protection_enabled   = false # two keys that can be regenerated; keeps the environment removable
  # Container Apps on the consumption plan have no fixed outbound address; every read needs an Entra
  # token of an identity with a role below.
  public_network_access_enabled = true
  tags                          = local.tags

  lifecycle {
    prevent_destroy = true # holds the keys: removing it needs a deliberate code change
  }
}

# Both identities read secrets; neither can write or list them beyond what the role allows.
resource "azurerm_role_assignment" "app_reads_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = data.azurerm_user_assigned_identity.app.principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "automation_reads_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = data.azurerm_user_assigned_identity.automation.principal_id
  principal_type       = "ServicePrincipal"
}

locals {
  # Unversioned: Container Apps picks up a new version of a secret within 30 minutes and restarts
  # the revisions that use it (https://learn.microsoft.com/azure/container-apps/manage-secrets).
  automation_key_secret = "${azurerm_key_vault.main.vault_uri}secrets/automation-api-key"
  signing_key_secret    = "${azurerm_key_vault.main.vault_uri}secrets/mailgun-signing-key"
  automation_url        = "https://automation.${azurerm_container_app_environment.main.default_domain}"
}

resource "azurerm_container_app" "automation" {
  count                        = var.automation_enabled ? 1 : 0
  name                         = "automation"
  container_app_environment_id = azurerm_container_app_environment.main.id
  resource_group_name          = data.azurerm_resource_group.environment.name
  revision_mode                = "Single"
  max_inactive_revisions       = 3
  workload_profile_name        = "Consumption"
  tags                         = local.tags

  # Its own identity: it pulls its image and reads its one key, nothing else (no storage, no AI).
  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.automation.id]
  }

  registry {
    server   = data.azurerm_container_registry.main.login_server
    identity = data.azurerm_user_assigned_identity.automation.id
  }

  secret {
    name                = "automation-api-key"
    identity            = data.azurerm_user_assigned_identity.automation.id
    key_vault_secret_id = local.automation_key_secret
  }

  # Public: the mail service posts to /webhook/inbound-email. The editor is off in the image.
  ingress {
    external_enabled = true
    target_port      = 5678
    transport        = "auto"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1 # SQLite inside the image: one writer (ADR-0030)
    # Stays up 15 minutes after the last request: if a cold start makes the mail service time out,
    # its retry 10 minutes later finds n8n warm (ADR-0030).
    cooldown_period_in_seconds = 900

    container {
      name   = "automation"
      image  = var.images["automation"]
      cpu    = 0.75
      memory = "1.5Gi" # about 750 MiB when idle (spike, ADR-0030)

      env {
        name  = "BELEGFLUSS_API_URL"
        value = local.api_url
      }
      env {
        name        = "BELEGFLUSS_AUTOMATION_API_KEY"
        secret_name = "automation-api-key"
      }
      env {
        name  = "N8N_PROXY_HOPS"
        value = "1" # behind the Container Apps proxy
      }

      readiness_probe {
        transport        = "HTTP"
        port             = 5678
        path             = "/healthz"
        interval_seconds = 3
      }
      liveness_probe {
        transport = "HTTP"
        port      = 5678
        path      = "/healthz"
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].container[0].image]
    precondition {
      condition     = contains(keys(var.images), "automation")
      error_message = "images needs an automation image when automation_enabled is true."
    }
  }

  depends_on = [azurerm_role_assignment.automation_reads_secrets]
}
