# Monitoring (ADR-0025): Application Insights in the environment's Log Analytics workspace, alerts
# that email the owner, and a workbook as the dashboard. Everything here is free within the
# limits in docs/COSTS.md (M5a): data shares the workspace's daily cap, and the 4 alert rules are
# 4 time series per environment, within the 10 free ones.

resource "azurerm_application_insights" "main" {
  name                 = "appi-belegfluss-${var.environment}"
  location             = var.location
  resource_group_name  = data.azurerm_resource_group.environment.name
  workspace_id         = azurerm_log_analytics_workspace.main.id
  application_type     = "web"
  retention_in_days    = 30
  daily_data_cap_in_gb = var.log_daily_quota_gb
  # Keyless: only Microsoft Entra-authenticated telemetry is accepted (the app identity below).
  local_authentication_enabled = false
  tags                         = local.tags
}

resource "azurerm_role_assignment" "app_telemetry" {
  scope                = azurerm_application_insights.main.id
  role_definition_name = "Monitoring Metrics Publisher"
  principal_id         = data.azurerm_user_assigned_identity.app.principal_id
  principal_type       = "ServicePrincipal"
}

# --- Alerts: each fires when its count in 15 minutes is above the threshold ---

data "azurerm_monitor_action_group" "owner" {
  name                = "ag-belegfluss-owner" # infra/shared
  resource_group_name = "rg-belegfluss-shared"
}

locals {
  # Worker jobs are "requests" too (one span per document), so failed requests include failed jobs.
  # Application Insights counts every 4xx answer as a failed request. Client errors aren't ours to
  # fix, and internet scanners cause 401s and 404s, so the codes the API answers with are excluded.
  client_errors = ["400", "401", "403", "404", "405", "409", "413", "415", "422"]

  alerts = {
    failed-requests = {
      description = "API requests answered with a server error, or document jobs that failed."
      metric      = "requests/failed"
      threshold   = 3
      severity    = 2
      dimension   = { name = "request/resultCode", operator = "Exclude", values = local.client_errors }
    }
    failed-dependencies = {
      description = "Calls to the validator, Azure OpenAI, storage or the database that failed."
      metric      = "dependencies/failed"
      threshold   = 3
      severity    = 2
      dimension   = null
    }
    exceptions = {
      description = "Unhandled exceptions in the API or the worker."
      metric      = "exceptions/count"
      threshold   = 3
      severity    = 2
      dimension   = null
    }
    error-logs = {
      description = "Log records at ERROR: something a person should look at (worker.py)."
      metric      = "traces/count"
      threshold   = 0
      severity    = 1
      dimension   = { name = "trace/severityLevel", operator = "Include", values = ["3", "4"] } # Error, Critical
    }
  }
}

resource "azurerm_monitor_metric_alert" "main" {
  for_each            = local.alerts
  name                = "belegfluss-${var.environment}-${each.key}"
  resource_group_name = data.azurerm_resource_group.environment.name
  scopes              = [azurerm_application_insights.main.id]
  description         = "${each.value.description} Runbook: docs/runbooks/alerts.md#${each.key}"
  severity            = each.value.severity
  window_size         = "PT15M"
  frequency           = "PT5M"
  auto_mitigate       = true
  tags                = local.tags

  criteria {
    metric_namespace = "microsoft.insights/components"
    metric_name      = each.value.metric
    aggregation      = "Count"
    operator         = "GreaterThan"
    threshold        = each.value.threshold

    dynamic "dimension" {
      for_each = each.value.dimension == null ? [] : [each.value.dimension]
      content {
        name     = dimension.value.name
        operator = dimension.value.operator
        values   = dimension.value.values
      }
    }
  }

  action {
    action_group_id = data.azurerm_monitor_action_group.owner.id
  }
}

# --- Dashboard ---

resource "azurerm_application_insights_workbook" "main" {
  name                = uuidv5("url", "https://github.com/LomadaDharmateja/belegfluss/workbook/${var.environment}")
  location            = var.location
  resource_group_name = data.azurerm_resource_group.environment.name
  display_name        = "Belegfluss ${var.environment}"
  source_id           = lower(azurerm_application_insights.main.id)
  category            = "workbook"
  data_json           = jsonencode(jsondecode(file("${path.module}/workbook.json")))
  tags                = local.tags
}
