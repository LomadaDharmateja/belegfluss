# Azure OpenAI for this environment's AI reading (ADR-0016). dev uses the account from M2b, which
# the shared stack manages (ai-dev.tf) and the pipeline passes in as openai_endpoint. prod gets its
# own account here (M4b): its own rate limit and logs, and only prod's app identity may call it.
# Keys are switched off: Entra ID only. Pay per use, no fixed cost (COSTS.md).

resource "azurerm_cognitive_account" "openai" {
  count                         = var.create_openai ? 1 : 0
  name                          = "oai-belegfluss-${var.environment}-${var.name_suffix}"
  resource_group_name           = data.azurerm_resource_group.environment.name
  location                      = var.ai_location
  kind                          = "OpenAI"
  sku_name                      = "S0"
  custom_subdomain_name         = "oai-belegfluss-${var.environment}-${var.name_suffix}" # needed for Entra sign-in
  local_auth_enabled            = false
  public_network_access_enabled = true # Entra token required; private network in M9
  tags                          = local.tags
}

# Same model and settings as dev (shared/ai-dev.tf), so the M3 evaluation applies to prod too.
resource "azurerm_cognitive_deployment" "gpt" {
  count                  = var.create_openai ? 1 : 0
  name                   = "gpt-5.4-mini" # the app's default BELEGFLUSS_OPENAI_DEPLOYMENT
  cognitive_account_id   = azurerm_cognitive_account.openai[0].id
  rai_policy_name        = "Microsoft.DefaultV2"
  version_upgrade_option = "OnceNewDefaultVersionAvailable"

  model {
    format  = "OpenAI"
    name    = "gpt-5.4-mini"
    version = "2026-03-17"
  }

  sku {
    name     = "DataZoneStandard" # processed only inside the EU data zone (ADR-0016)
    capacity = 100                # thousand tokens per minute; a rate limit, not a cost
  }
}

# Allowed for the pipeline by the condition on its role-granting right (shared/main.tf).
resource "azurerm_role_assignment" "app_openai" {
  count                = var.create_openai ? 1 : 0
  scope                = azurerm_cognitive_account.openai[0].id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = data.azurerm_user_assigned_identity.app.principal_id
  principal_type       = "ServicePrincipal"
}

locals {
  openai_endpoint = var.create_openai ? azurerm_cognitive_account.openai[0].endpoint : var.openai_endpoint
}
