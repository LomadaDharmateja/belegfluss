variable "subscription_id" {
  type = string
}

variable "name_suffix" {
  description = "Same suffix as in bootstrap and shared."
  type        = string
}

variable "location" {
  description = "The resource group and KEDA's identity: next to the apps and the database (ADR-0021)."
  type        = string
  default     = "northeurope"
}

variable "cluster_location" {
  description = <<-EOT
    The cluster and its gateway address. Not North Europe: on 2026-12-10 AKS refused every VM size
    there for this subscription (NotAvailableForSubscription or quota 0). Sweden Central offers
    4-vCPU D sizes with quota (ADR-0036). The data stays in North Europe.
  EOT
  type        = string
  default     = "swedencentral"
}

variable "cluster_enabled" {
  description = "true only during a working session (ADR-0036: 20 cluster-hours, €6)."
  type        = bool
  default     = false
}

variable "kubernetes_version" {
  description = "The default minor version in North Europe on 2026-12-10 (az aks get-versions)."
  type        = string
  default     = "1.36"
}

variable "node_vm_size" {
  description = "4 vCPU, 16 GiB, €0.1768 an hour in Sweden Central (ADR-0036)."
  type        = string
  default     = "Standard_D4as_v6"
}
