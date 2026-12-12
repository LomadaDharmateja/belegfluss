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

output "open_model_url" {
  description = "vLLM's OpenAI-compatible server (needs the API key); empty while gpu_enabled is false."
  value       = var.gpu_enabled ? "https://${azurerm_container_app.open_model[0].ingress[0].fqdn}" : ""
}

output "mail_domain_records" {
  description = "DNS records for the own mail domain (M10b): add them at the registrar, then verify."
  value       = var.mail_domain != "" ? azurerm_email_communication_service_domain.custom[0].verification_records : null
}
