# The fine-tuned open model on a serverless GPU (M7, ADR-0033): vLLM's OpenAI-compatible server.
#
# - Its own environment in Sweden Central: serverless T4 GPUs aren't offered in North Europe
#   (https://learn.microsoft.com/azure/container-apps/gpu-serverless-overview, "Supported regions").
#   Logs go to the same workspace.
# - Scales to zero: no charge while idle ("Idle usage charges don't apply to serverless GPU apps").
#   Awake, a replica costs about $1.64 an hour (GPU, 8 vCPU, 56 GiB; COSTS.md M7). A cold start
#   pulls the vLLM image and downloads the model, so it takes minutes (measured in M7.md).
# - The model is public on Hugging Face, pinned by revision; the image is pinned by digest.
# - The server answers only with the API key from Key Vault (written by
#   scripts/azure/open-model-key.ps1, never by Terraform). Prompts are not logged (vLLM default).
# - Only where `gpu_enabled` is true (GitHub variable GPU_ENABLED): dev for M7. Nothing in the app
#   calls it yet; the evaluation does (docs/runbooks/open-model.md).

locals {
  gpu_location       = "swedencentral"
  open_model_key_uri = "${azurerm_key_vault.main.vault_uri}secrets/open-model-api-key"
}

resource "azurerm_container_app_environment" "gpu" {
  count                      = var.gpu_enabled ? 1 : 0
  name                       = "cae-belegfluss-gpu-${var.environment}"
  resource_group_name        = data.azurerm_resource_group.environment.name
  location                   = local.gpu_location
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  logs_destination           = "log-analytics"
  tags                       = local.tags

  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }

  # Serverless T4 (16 GB): pay per second while a replica runs. No counts for consumption profiles.
  workload_profile {
    name                  = "gpu-t4"
    workload_profile_type = "Consumption-GPU-NC8as-T4"
  }
}

resource "azurerm_container_app" "open_model" {
  count                        = var.gpu_enabled ? 1 : 0
  name                         = "open-model"
  container_app_environment_id = azurerm_container_app_environment.gpu[0].id
  resource_group_name          = data.azurerm_resource_group.environment.name
  revision_mode                = "Single"
  workload_profile_name        = "gpu-t4"
  tags                         = local.tags

  lifecycle {
    precondition {
      condition     = var.open_model != "" && var.open_model_revision != ""
      error_message = "gpu_enabled needs OPEN_MODEL and OPEN_MODEL_REVISION (GitHub variables)."
    }
  }

  identity {
    type         = "UserAssigned"
    identity_ids = [local.identity_id]
  }

  secret {
    name                = "open-model-api-key"
    identity            = local.identity_id
    key_vault_secret_id = local.open_model_key_uri
  }

  ingress {
    external_enabled = true
    target_port      = 8000
    transport        = "http"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1

    http_scale_rule {
      name                = "http"
      concurrent_requests = "8"
    }

    container {
      name    = "vllm"
      image   = var.open_model_image
      command = ["vllm", "serve"]
      args = [
        var.open_model,
        "--revision", var.open_model_revision,
        "--served-model-name", "belegfluss-invoice",
        "--dtype", "half", # the T4 has no bfloat16
        "--max-model-len", "16384",
        "--limit-mm-per-prompt", jsonencode({ image = 3 }),
        "--port", "8000",
      ]
      cpu    = 8
      memory = "56Gi"

      # vLLM reads its API key from VLLM_API_KEY; /health stays open for the probes.
      env {
        name        = "VLLM_API_KEY"
        secret_name = "open-model-api-key"
      }

      # Up to 20 minutes for the image pull, the model download and the load.
      startup_probe {
        transport               = "HTTP"
        path                    = "/health"
        port                    = 8000
        initial_delay           = 60
        interval_seconds        = 30
        timeout                 = 5
        failure_count_threshold = 40
      }

      liveness_probe {
        transport               = "HTTP"
        path                    = "/health"
        port                    = 8000
        interval_seconds        = 30
        timeout                 = 5
        failure_count_threshold = 3
      }
    }
  }
}
