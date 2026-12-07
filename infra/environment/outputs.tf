output "web_url" {
  value = local.web_url
}

output "api_url" {
  value = local.api_url
}

output "storage_account" {
  value = azurerm_storage_account.main.name
}

output "automation_url" {
  description = "n8n (webhooks only); empty while automation_enabled is false."
  value       = var.automation_enabled ? local.automation_url : ""
}

output "key_vault_name" {
  description = "Where scripts/azure/automation-secrets.ps1 writes the two keys."
  value       = azurerm_key_vault.main.name
}
