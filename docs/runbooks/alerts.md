# Runbook: alerts

Each alert email links to its section here. The alert rules live in `infra/environment/monitoring.tf`
([ADR-0025](../decisions/0025-telemetry-opentelemetry-keyless-no-key-vault-yet.md)). Each rule counts over the last
15 minutes, is checked every 5 minutes, and resolves itself when the count drops.

## First steps for any alert

1. **Is it real?**
   - Open the workbook "Belegfluss \<env\>" (Azure portal → Monitor → Workbooks), section "Failures".
   - Or run the queries below in Application Insights → Logs.
2. **Is a user affected?**
   - A failed API request or a failed job: yes.
   - A failed dependency that was retried and then succeeded: probably not. Check the job outcome.
3. **Did a deploy just happen?** Look at the GitHub Actions `deploy` runs. If the last deploy is the cause, deploy
   the previous digest again (re-run the last good `deploy` run).
4. **Write it down:** a short entry in `docs/incidents/` from [the template](../incidents/TEMPLATE.md) when users
   were affected or the cause was new.

To silence a noisy rule while you fix it, switch it off and on again afterwards. Terraform would also switch it back
on with the next deploy:

```
az monitor metrics alert update --resource-group rg-belegfluss-<env> --name belegfluss-<env>-<rule> --enabled false
```

## The alert fired, but no email came

1. **Did it fire?** Azure portal → Monitor → Alerts. The alert's history should show "Action group
   ag-belegfluss-owner executed". If it shows nothing, the rule didn't fire: check its metric against its threshold.
2. **Is the address verified?**
   - Azure Monitor delivers email only to addresses verified with a one-time code ([Microsoft](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/action-groups)).
   - The CLI shows "Enabled" either way. The portal's action group overview shows the column "Email verification".
   - Fix: the action group → **Resend**, then enter the new code within 30 minutes.
3. **Spam and filters:** the sender is `azure-noreply@microsoft.com`.
4. **Prove it:** the action group → **Test action group** (email). The email must arrive.

## failed-requests

**Meaning:** more than 3 API requests answered with a server error, or document jobs ended in an error, in 15
minutes. Worker jobs are recorded as requests named `process document`. Client errors (the 4xx codes the API
answers with) don't count: Application Insights marks them failed, but they aren't ours to fix.

```kusto
requests
| where timestamp > ago(1h) and not(success) and not(resultCode startswith "4")
| project timestamp, cloud_RoleName, name, resultCode, operation_Id,
          outcome = tostring(customDimensions["belegfluss.outcome"])
| order by timestamp desc
```

**Common causes:**
- **`process document` with outcome `gave_up`:** a document failed 5 times. The cause is usually a dependency (see
  the next section).
- **`process document` with outcome `error`:** a bug. The span has the exception type, and the worker log has
  the document ID.
- **API 5xx:** look at the exceptions for the same `operation_Id`.

**Next:** open one `operation_Id` in "Transaction search" to see the whole trace: request, queue, worker, validator,
AI and database.

## failed-dependencies

**Meaning:** more than 3 calls to the validator, Azure OpenAI, storage or the database failed in 15 minutes.

```kusto
dependencies
| where timestamp > ago(1h) and not(success)
| summarize count(), last = max(timestamp) by type, target, resultCode
| order by last desc
```

**Common causes:**
- **Validator** (target `validator`, connection errors): it was starting from zero, or it was down. The worker
  retries, and failures only during a cold start are expected. Several in a row mean the validator is broken: check
  `az containerapp revision list -n validator -g rg-belegfluss-<env>`.
- **Azure OpenAI** 429 or 5xx: throttling or a service problem. The worker retries, and the document waits.
- **Storage or database** 401/403: an identity or role problem. Was a role assignment removed?

## exceptions

**Meaning:** more than 3 unhandled exceptions in 15 minutes.

```kusto
exceptions
| where timestamp > ago(1h)
| summarize count(), last = max(timestamp) by cloud_RoleName, type, outerMessage
| order by last desc
```

Belegfluss records exception *types* only; library exceptions can carry a message. If a message ever contains
document content, treat it as a privacy incident: write it down and fix the source.

## error-logs

**Meaning:** a Belegfluss log record at ERROR, which means a person should look (`worker.py`):
- an unreadable queue message (moved to the poison queue)
- a document given up after 5 attempts (status `failed`)
- an unexpected exception while processing (a bug)

```kusto
traces
| where timestamp > ago(1h) and severityLevel >= 3
| project timestamp, cloud_RoleName, message, operation_Id
| order by timestamp desc
```

**Next:**
- The poison queue keeps the message for inspection: `<queue>-poison` in the environment's storage account.
- A document marked `failed` can be uploaded again by the user once the cause is fixed.

## Uptime probe failed (GitHub email, not an Azure alert)

The workflow `uptime` could not reach the web app or the API within 90 seconds, including retries. Check:
- Did the last deploy fail?
- Are the revisions running (`az containerapp revision list`)?
- Are the Azure status pages green?
- Re-run the workflow by hand to see whether it was a one-off.
