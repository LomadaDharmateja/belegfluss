variable "subscription_id" {
  type = string
}

variable "location" {
  description = "Storage, logs and, unless apps_location says otherwise, the apps: next to the database (ADR-0021: North Europe)."
  type        = string
  default     = "northeurope"
}

variable "apps_location" {
  description = <<-EOT
    Region of the Container Apps environment, its apps and jobs; empty means var.location. This subscription may
    have one environment per region (quota, 2026-11-29; the automatic increase was refused), and dev's is in
    North Europe, so prod's runs in Germany West Central, 27 ms from its data (ADR-0024).
  EOT
  type        = string
  default     = ""
}

variable "environment" {
  description = "dev or prod."
  type        = string
  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "dev or prod."
  }
}

variable "name_suffix" {
  description = "Same suffix as in bootstrap and shared."
  type        = string
}

variable "images" {
  description = "Images used when an app is first created; later deploys update them outside Terraform."
  type        = map(string)
  validation {
    condition     = alltrue([for name in ["api", "web", "validator"] : contains(keys(var.images), name)])
    error_message = "Needs api, web and validator."
  }
}

variable "log_daily_quota_gb" {
  description = "Daily log cap. Two environments at 0.08 GB stay below the free 5 GB a month."
  type        = number
  default     = 0.08
}

# --- Sign-in (Entra External ID): public identifiers, not secrets (docs/setup/entra-external-id.md) ---

variable "auth_issuer" {
  type = string
}

variable "auth_jwks_url" {
  type = string
}

variable "auth_audience" {
  description = "The API's application (client) ID."
  type        = string
}

variable "entra_client_id" {
  description = "The web app's application (client) ID."
  type        = string
}

variable "entra_tenant_subdomain" {
  type = string
}

variable "entra_tenant_id" {
  type = string
}

variable "entra_api_scope" {
  type = string
}

variable "openai_endpoint" {
  description = "Endpoint of an existing Azure OpenAI account (dev). Empty, without create_openai, switches AI reading off."
  type        = string
  default     = ""
}

variable "create_openai" {
  description = "Create this environment's own Azure OpenAI account (prod, ai.tf) instead of using openai_endpoint."
  type        = bool
  default     = false
}

variable "ai_location" {
  description = "Azure OpenAI region: Germany West Central, in the EU data zone (ADR-0016), like dev's account."
  type        = string
  default     = "germanywestcentral"
}
