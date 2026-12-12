variable "subscription_id" {
  type = string
}

variable "location" {
  description = "Apps, storage and logs, next to the database (ADR-0021: North Europe)."
  type        = string
  default     = "northeurope"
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

variable "email_out_enabled" {
  description = <<-EOT
    Email out (ADR-0032): let the API and the sweep job send email through Azure Communication Services.
    GitHub variable EMAIL_OUT_ENABLED. Prod stays off until the mail domain is bound (M10).
  EOT
  type        = bool
  default     = false
}

variable "automation_enabled" {
  description = <<-EOT
    Invoices by email (ADR-0031): run n8n and give the API its keys. Set to true (GitHub variable
    AUTOMATION_ENABLED) only after scripts/azure/automation-secrets.ps1 has written both keys to Key Vault.
  EOT
  type        = bool
  default     = false
}

variable "inbound_mail_domain" {
  description = "Domain of the inbox addresses (<token>@<domain>). Empty = the email inbox is unavailable."
  type        = string
  default     = ""
}

variable "web_domain" {
  description = <<-EOT
    The web's own address, e.g. app.invoklar.de (M10b, ADR-0040). Bind it first with a free managed
    certificate (scripts/azure/web-domain.ps1), then set the GitHub variable WEB_DOMAIN: email links use
    it, and the API accepts calls from it and from the default address. Empty = the default address.
  EOT
  type        = string
  default     = ""
}

variable "mail_domain" {
  description = <<-EOT
    Sender domain for emails out, e.g. mail.invoklar.de (M10b). Setting it (GitHub variable MAIL_DOMAIN)
    creates the domain in the Email service; output mail_domain_records lists the DNS records to add.
  EOT
  type        = string
  default     = ""
}

variable "mail_domain_verified" {
  description = <<-EOT
    Set to true (GitHub variable MAIL_DOMAIN_VERIFIED) once Azure shows the mail domain as verified
    (scripts/azure/mail-domain.ps1): Azure connects only verified domains, and the apps then send from it.
  EOT
  type        = bool
  default     = false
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

# The provider's details for the Impressum (§ 5 DDG), shown publicly by the web app (ADR-0027). They
# come from GitHub environment secrets (scripts/azure/impressum.ps1), so they are never in git, and
# "sensitive" keeps them out of the public run logs. Empty: the page says "not configured".
variable "impressum_name" {
  type      = string
  default   = ""
  sensitive = true
}

variable "impressum_address" {
  description = "One line, with | between the lines of the postal address."
  type        = string
  default     = ""
  sensitive   = true
}

variable "impressum_email" {
  type      = string
  default   = ""
  sensitive = true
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

variable "gpu_enabled" {
  description = <<-EOT
    The fine-tuned open model on a serverless GPU (M7, ADR-0033), GitHub variable GPU_ENABLED. Set it
    only after scripts/azure/open-model-key.ps1 has written the API key to Key Vault. Dev only.
  EOT
  type        = bool
  default     = false
}

variable "open_model" {
  description = "The model on Hugging Face (public), e.g. <user>/belegfluss-qwen3-vl-2b-invoice. GitHub variable OPEN_MODEL."
  type        = string
  default     = ""
}

variable "open_model_revision" {
  description = "The model's commit on Hugging Face, so a run is reproducible. GitHub variable OPEN_MODEL_REVISION."
  type        = string
  default     = ""
}

variable "open_model_image" {
  description = "vLLM's OpenAI-compatible server, pinned by digest (Docker Hub vllm/vllm-openai:v0.34.0)."
  type        = string
  default     = "docker.io/vllm/vllm-openai@sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1"
}
