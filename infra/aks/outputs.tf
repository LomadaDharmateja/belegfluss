output "gateway_ip" {
  value = azurerm_public_ip.gateway.ip_address
}

output "gateway_host" {
  description = "The cluster's public name (Azure's free one): the AKS_HOST secret of the dev environment."
  value       = azurerm_public_ip.gateway.fqdn
}

output "cluster_name" {
  value = var.cluster_enabled ? local.cluster.name : null
}

output "keda_client_id" {
  value = azurerm_user_assigned_identity.keda.client_id
}
