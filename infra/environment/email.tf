# Sending email (M6b, ADR-0032): Azure Communication Services, keyless.
#
# The API and the sweep job send with the app identity and the custom role "Belegfluss email sender"
# (infra/shared). Until the mail domain is bound (M10) the sender is Azure's managed domain
# (donotreply@<guid>.azurecomm.net: 10 emails an hour per subscription, not raisable). The resources
# exist in every environment and cost nothing at rest; var.email_out_enabled (the GitHub variable
# EMAIL_OUT_ENABLED) decides whether the apps send. Data location Europe: Microsoft processes the
# message content there.
#
# The Communication Service also has access keys, and the provider keeps them in the Terraform
# state. Belegfluss never reads them; the state lives in the locked-down tfstate account (ADR-0020).

resource "azurerm_email_communication_service" "main" {
  name                = "ecs-belegfluss-${var.environment}-${var.name_suffix}"
  resource_group_name = data.azurerm_resource_group.environment.name
  data_location       = "Europe"
  tags                = local.tags
}

resource "azurerm_email_communication_service_domain" "managed" {
  name                             = "AzureManagedDomain"
  email_service_id                 = azurerm_email_communication_service.main.id
  domain_management                = "AzureManaged"
  user_engagement_tracking_enabled = false # no open or click tracking
  tags                             = local.tags
}

resource "azurerm_communication_service" "main" {
  name                = "acs-belegfluss-${var.environment}-${var.name_suffix}"
  resource_group_name = data.azurerm_resource_group.environment.name
  data_location       = "Europe"
  tags                = local.tags
}

resource "azurerm_communication_service_email_domain_association" "main" {
  communication_service_id = azurerm_communication_service.main.id
  email_service_domain_id  = azurerm_email_communication_service_domain.managed.id
}

resource "azurerm_role_assignment" "app_sends_email" {
  scope                = azurerm_communication_service.main.id
  role_definition_name = "Belegfluss email sender"
  principal_id         = data.azurerm_user_assigned_identity.app.principal_id
  principal_type       = "ServicePrincipal"
}

locals {
  email_env = var.email_out_enabled ? {
    BELEGFLUSS_EMAIL_SENDER_KIND    = "acs"
    BELEGFLUSS_EMAIL_ENDPOINT       = "https://${azurerm_communication_service.main.hostname}"
    BELEGFLUSS_EMAIL_SENDER_ADDRESS = "DoNotReply@${azurerm_email_communication_service_domain.managed.from_sender_domain}"
  } : {}
}
