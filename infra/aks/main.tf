# AKS rehearsal (M8, ADR-0036): applied by the owner, like shared. A cluster next to dev that runs
# dev's images against dev's data, as dev's app identity (workload identity). Time-boxed: about €0.23
# an hour while the cluster exists, so `cluster_enabled` removes it after each session and
# `terraform destroy` removes the rest at the end. Nothing here holds a key or a password.
#
# Kept when the cluster is off: the resource group, the reserved gateway address and its name (about
# €0.0046 an hour) and KEDA's identity (free).

terraform {
  required_version = "~> 1.17.0"
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "~> 5.15.0" }
  }
  backend "azurerm" {
    # Partial configuration: storage_account_name comes from -backend-config (docs/runbooks/aks.md).
    resource_group_name = "rg-belegfluss-tfstate"
    container_name      = "tfstate-shared"
    key                 = "aks.tfstate"
    use_azuread_auth    = true
  }
}

provider "azurerm" {
  features {}
  subscription_id                 = var.subscription_id
  resource_provider_registrations = "none"
  storage_use_azuread             = true
}

data "azurerm_client_config" "owner" {}

locals {
  tags = { project = "belegfluss", managed_by = "terraform", stack = "aks", environment = "dev" }
  # The chart's namespace and service accounts (deploy/helm/belegfluss) and the KEDA add-on's operator.
  backend_subject = "system:serviceaccount:belegfluss:belegfluss-backend"
  keda_subject    = "system:serviceaccount:kube-system:keda-operator"
  cluster         = var.cluster_enabled ? azurerm_kubernetes_cluster.main[0] : null
}

# --- What the rehearsal uses from dev and shared (unchanged by this stack) ---

data "azurerm_user_assigned_identity" "app" {
  name                = "id-belegfluss-app-dev"
  resource_group_name = "rg-belegfluss-shared"
}

data "azurerm_user_assigned_identity" "deploy" {
  name                = "id-belegfluss-deploy-dev"
  resource_group_name = "rg-belegfluss-tfstate"
}

data "azurerm_container_registry" "main" {
  name                = "crbelegfluss${var.name_suffix}"
  resource_group_name = "rg-belegfluss-shared"
}

data "azurerm_storage_account" "dev" {
  name                = "stbelegflussdev${var.name_suffix}"
  resource_group_name = "rg-belegfluss-dev"
}

# --- Kept between sessions ---

resource "azurerm_resource_group" "aks" {
  name     = "rg-belegfluss-aks"
  location = var.location
  tags     = local.tags
}

# The gateway's address. Reserved here rather than in the cluster's node group, so it survives
# `cluster_enabled = false`. Its name is Azure's free one, <label>.swedencentral.cloudapp.azure.com:
# the owner has no domain yet (that comes in M10, ADR-0036).
resource "azurerm_public_ip" "gateway" {
  name                = "pip-belegfluss-aks-gateway"
  resource_group_name = azurerm_resource_group.aks.name
  sku                 = "Standard"
  allocation_method   = "Static"
  domain_name_label   = "belegfluss-aks-${var.name_suffix}"
  location            = var.cluster_location
  tags                = local.tags
}

# KEDA reads the queue length as this identity: it may read the one queue and nothing else
# (Container Apps uses the full app identity for this).
resource "azurerm_user_assigned_identity" "keda" {
  name                = "id-belegfluss-keda-aks"
  resource_group_name = azurerm_resource_group.aks.name
  location            = var.location
  tags                = local.tags
}

resource "azurerm_role_assignment" "keda_reads_queue" {
  scope                = "${data.azurerm_storage_account.dev.id}/queueServices/default/queues/documents"
  role_definition_name = "Storage Queue Data Reader"
  principal_id         = azurerm_user_assigned_identity.keda.principal_id
  principal_type       = "ServicePrincipal"
}

# The pipeline (dev's deploy identity) may see whether a cluster exists, for the nightly guard.
resource "azurerm_role_assignment" "deploy_reads_aks" {
  scope                = azurerm_resource_group.aks.id
  role_definition_name = "Reader"
  principal_id         = data.azurerm_user_assigned_identity.deploy.principal_id
  principal_type       = "ServicePrincipal"
}

# --- The cluster (only while cluster_enabled) ---

# Accepted scan findings:
# - AZU-0041, no authorized IP ranges: the API server is public, because the GitHub runners'
#   addresses change. Every call still needs an Entra sign-in with Azure RBAC (no local accounts),
#   and the cluster lives only hours.
# - AZU-0040, no Container Insights: its Log Analytics ingestion costs money. The apps already send
#   their telemetry to Application Insights, and `kubectl top` and events cover the rest (ADR-0036).
#trivy:ignore:AZU-0041
#trivy:ignore:AZU-0040
resource "azurerm_kubernetes_cluster" "main" {
  count               = var.cluster_enabled ? 1 : 0
  name                = "aks-belegfluss"
  resource_group_name = azurerm_resource_group.aks.name
  location            = var.cluster_location
  dns_prefix          = "belegfluss"
  kubernetes_version  = var.kubernetes_version
  sku_tier            = "Free"
  # Pinned for the time box: no surprise upgrade or node reimage in the middle of a session.
  node_os_upgrade_channel = "None"

  oidc_issuer_enabled               = true
  workload_identity_enabled         = true
  local_account_disabled            = true
  role_based_access_control_enabled = true
  azure_active_directory_role_based_access_control {
    azure_rbac_enabled = true
    tenant_id          = data.azurerm_client_config.owner.tenant_id
  }

  identity {
    type = "SystemAssigned"
  }

  # One node, a second one only when the pods no longer fit (the autoscaling demo). 4 vCPU: the
  # system pool's documented minimum. A size AKS allows for this subscription, with quota (ADR-0036).
  default_node_pool {
    name                        = "system"
    vm_size                     = var.node_vm_size
    os_sku                      = "AzureLinux"
    os_disk_type                = "Managed"
    os_disk_size_gb             = 64
    auto_scaling_enabled        = true
    min_count                   = 1
    max_count                   = 2
    temporary_name_for_rotation = "systemtmp"
    tags                        = local.tags

    upgrade_settings {
      max_surge = "10%"
    }
  }

  # Pod addresses from an overlay range; Cilium enforces the chart's NetworkPolicies.
  network_profile {
    network_plugin      = "azure"
    network_plugin_mode = "overlay"
    network_data_plane  = "cilium"
    network_policy      = "cilium"
    load_balancer_sku   = "standard"
    outbound_type       = "loadBalancer"
  }

  # The cluster autoscaler adds nodes, not node auto-provisioning (which can't be stopped by the guard).
  node_provisioning_profile {
    mode = "Manual"
  }

  workload_autoscaler_profile {
    keda_enabled = true
  }

  # No persistent volumes: the data lives in PostgreSQL and Blob Storage. Fewer system pods.
  storage_profile {
    blob_driver_enabled         = false
    disk_driver_enabled         = false
    file_driver_enabled         = false
    snapshot_controller_enabled = false
  }

  tags = local.tags

  lifecycle {
    ignore_changes = [default_node_pool[0].node_count] # the autoscaler owns it
  }
}

# The gateway's load balancer service uses the reserved address in this group.
resource "azurerm_role_assignment" "cluster_uses_address" {
  count                = var.cluster_enabled ? 1 : 0
  scope                = azurerm_resource_group.aks.id
  role_definition_name = "Network Contributor"
  principal_id         = local.cluster.identity[0].principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "nodes_pull_images" {
  count                = var.cluster_enabled ? 1 : 0
  scope                = data.azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = local.cluster.kubelet_identity[0].object_id
  principal_type       = "ServicePrincipal"
}

# Workload identity: Entra trusts this cluster's tokens for exactly these two service accounts.
resource "azurerm_federated_identity_credential" "backend" {
  count                     = var.cluster_enabled ? 1 : 0
  name                      = "aks-belegfluss-backend"
  user_assigned_identity_id = data.azurerm_user_assigned_identity.app.id
  issuer                    = local.cluster.oidc_issuer_url
  audience                  = ["api://AzureADTokenExchange"]
  subject                   = local.backend_subject
}

resource "azurerm_federated_identity_credential" "keda" {
  count                     = var.cluster_enabled ? 1 : 0
  name                      = "aks-keda-operator"
  user_assigned_identity_id = azurerm_user_assigned_identity.keda.id
  issuer                    = local.cluster.oidc_issuer_url
  audience                  = ["api://AzureADTokenExchange"]
  subject                   = local.keda_subject
}

# Kubernetes access through Azure RBAC: the owner, and the pipeline (aks.yml installs the platform
# layer and the chart, so it is cluster admin of this temporary cluster; it may also stop it).
resource "azurerm_role_assignment" "owner_admin" {
  count                = var.cluster_enabled ? 1 : 0
  scope                = local.cluster.id
  role_definition_name = "Azure Kubernetes Service RBAC Cluster Admin"
  principal_id         = data.azurerm_client_config.owner.object_id
}

resource "azurerm_role_assignment" "deploy_admin" {
  for_each = var.cluster_enabled ? toset([
    "Azure Kubernetes Service RBAC Cluster Admin",
    "Azure Kubernetes Service Contributor Role",
  ]) : toset([])
  scope                = local.cluster.id
  role_definition_name = each.key
  principal_id         = data.azurerm_user_assigned_identity.deploy.principal_id
  principal_type       = "ServicePrincipal"
}
