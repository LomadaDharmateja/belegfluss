output "gateway_ip" {
  description = "The address for the owner's DNS record (aks.<domain>, type A)."
  value       = azurerm_public_ip.gateway.ip_address
}

output "cluster_name" {
  value = var.cluster_enabled ? local.cluster.name : null
}

output "keda_client_id" {
  value = azurerm_user_assigned_identity.keda.client_id
}
