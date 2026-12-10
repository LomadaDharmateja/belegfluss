variable "subscription_id" {
  type = string
}

variable "name_suffix" {
  description = "Same suffix as in bootstrap and shared."
  type        = string
}

variable "location" {
  description = "Next to the apps and the database (ADR-0021)."
  type        = string
  default     = "northeurope"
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
  description = "4 vCPU, 16 GiB, €0.1841 an hour (ADR-0036)."
  type        = string
  default     = "Standard_D4as_v7"
}
