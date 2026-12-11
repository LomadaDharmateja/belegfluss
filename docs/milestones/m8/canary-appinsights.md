# Canary split, counted in Application Insights (M8, 2026-12-11)

**Setup:**
- **The release:** `aks.yml canary`. The stable copies run `520bf5d`, and the canary copy runs `e9c1dc1` at weight 10.
- **The traffic:** 400 requests to `https://<host>/api/me` from the owner's machine, 07:52:38–07:54:10 UTC. All 400
  answered 401, as expected without sign-in. `/health` isn't traced (`telemetry.py`), so `/me` is the counted path.

**The query** (dev's Log Analytics workspace, through `az rest` against `api.loganalytics.io`):

```kusto
AppRequests
| where TimeGenerated between (datetime(2026-12-11T07:52:00Z) .. datetime(2026-12-11T07:55:00Z))
| where AppRoleName startswith 'aks.' and Name has '/me'
| summarize requests = count() by AppRoleName, AppVersion
```

| AppRoleName | AppVersion | Requests | Share |
|---|---|---:|---:|
| aks.belegfluss-api | 520bf5dea420eb5c89c73b294b3bb7f310debb3f (stable) | 360 | 90 % |
| aks.belegfluss-api | e9c1dc112774a9bca8ea1ef4e0af3d35592c42c1 (canary) | 40 | 10 % |

**What it shows:**
- **The HTTPRoute's 90/10 weights split real traffic exactly.**
- **AKS telemetry is kept apart** from dev's Container Apps by the role name `aks.…`
  (`OTEL_RESOURCE_ATTRIBUTES=service.namespace=aks`).
