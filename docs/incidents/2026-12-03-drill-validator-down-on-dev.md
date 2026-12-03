# 2026-12-03: Drill, validator switched off on dev; found: alert emails were never delivered

This was a planned drill, not a real incident. It tests the whole alert path: a dependency fails, the worker gives up,
the alert fires, the owner gets an email. The last step failed, and that failure is the drill's real finding.

- **Status:** resolved (2026-12-03): the address is verified, and the test email arrived at 22:52 UTC
- **Environment:** dev (the finding affects prod too: both use the same action group)
- **Severity:**
  - **Users:** none. It was planned, on dev, with an official test invoice.
  - **The finding:** from 2026-12-02 on, no alert email from either environment could reach the owner.
- **Detected by:** the drill. The owner's mailbox had no alert email.

## Summary

The dev validator was switched off for about 9 minutes, and one official test XML was uploaded. The worker tried 5
times, then gave up and logged an error. Both expected alerts fired, and Azure ran the owner's action group 4 times,
but **no email arrived**.

**Cause:** Azure Monitor now requires every email receiver to be verified with a one-time code within 30 minutes of
saving the action group. The code sent on 2026-12-02 was never entered, and Microsoft's docs say "An unverified
receiver can't receive alert or test notifications" ([Microsoft Learn: action groups][ag]).

Without the drill, the first real problem would have gone unnoticed.

## Timeline (UTC)

| Time | What happened |
|---|---|
| 2026-12-02 22:13:56 | The shared stack's apply saved the action group (activity log) |
| 2026-12-02 22:14 | Azure sent "Verify your email for Azure Monitor action group" with a one-time code, valid for 30 minutes. Nothing in the plan said to expect it, and it wasn't used. |
| 11:09:04 | Drill: validator revision deactivated (activity log) |
| 11:13:32 | One official test XML uploaded |
| 11:14:13–11:16:14 | 5 attempts, 30 s apart. Each validator call failed (HTTP 404, no active revision) and logged a warning. |
| 11:16:45 | The worker gave up: the document is "failed", and one ERROR log record was written |
| 11:17:47 | Validator revision reactivated (activity log) |
| 11:18:01 → 11:18:03 | The next official test XML was uploaded and processed normally |
| 11:19:45 | **`error-logs` fired** (1 error record > 0); the action group ran at 11:19:46 |
| 11:21:11 | **`failed-dependencies` fired** (5 failed calls > 3); the action group ran at 11:21:12 |
| 11:43:48 | `error-logs` resolved by itself; the action group ran again (the "Resolved" email) |
| 11:46:16 | `failed-dependencies` resolved by itself; the action group ran again |
| about 20:30 | The owner reported no email. Checks: the metrics were over the thresholds, both alerts fired, the action group ran 4 times, the receiver showed "Enabled", and the address was the same one the budget alerts reach |
| about 20:45 | Mailbox search, with the owner's OK: no alert email, only the verification email from 2026-12-02 |
| 22:49 | Claude selected **Resend** in the portal. The action group's overview showed "Email verification: Pending" |
| 22:50 | The owner entered the new code; Azure sent "You're now in the belegfluss action group" |
| 22:52 | Test notification (metric alert): "Complete", and the email arrived in the owner's inbox at once |

## Impact

- **Users:** none (dev, no users).
- **Data:** one test document ended as "failed", as intended.
- **Detection:** for about 22 hours, alerts from dev and prod fired without reaching anyone. Budget alerts were not
  affected: budgets email the address directly, not through the action group.

## Cause

- **Direct:** the action group's only email receiver was never verified, so Azure delivered nothing.
- **Why it wasn't caught earlier:**
  - **The requirement is new,** and my plan didn't know it. Microsoft's page carries the date 2026-07-21.
  - **The read-backs couldn't show it:**
    - The CLI and the API show the receiver as "Enabled" even when it isn't verified, and Microsoft's page names no
      property for the verification status.
    - Only the portal shows it: the action group's overview has a column "Email verification" ("Pending").
    - "Alerts enabled and linked to the action group" was true and still not enough.
  - **The verification email arrived late in the evening,** in the middle of the deployment work. Its code expired
    after 30 minutes.
  - **The planned test notification wasn't sent before the drill,** because the drill was going to prove the same
    path. Sending it would have shown the gap a day earlier.

## What the drill showed

- **Alerts fired as designed:**

  | Alert | Metric (5-min buckets) | Fired? |
  |---|---|---|
  | `failed-dependencies` | `dependencies/failed`: 5 at 11:15 | yes, Sev 2 |
  | `error-logs` | `traces/count` at severity 3: 1 at 11:15 | yes, Sev 1 |
  | `failed-requests` | `requests/failed`: 1 at 11:15 (the job span that gave up) | no: 1 is not more than 3 |
  | `exceptions` | `exceptions/count`: 0 | no: the worker handled the failures |

- **Time to alert:**
  - `error-logs`: 3 minutes after the error record.
  - `failed-dependencies`: about 5 minutes after the 4th failed call. It checks every 5 minutes over 15.
- **Self-resolving:** both resolved about 25 minutes after firing. The 15-minute window had to be clean first.
- **Recovery needed nothing:** once the validator was back, the next document worked, and nothing had to be
  restarted.
- **The provider registration wasn't needed:** the fired-alert list (`Microsoft.AlertsManagement/alerts`) answered,
  although that provider shows "NotRegistered" on the subscription.

## What helped, what didn't

- **Helped:**
  - **Each alert's history** ("Alert fired", then "Action group … executed") separated "didn't fire" from "wasn't
    delivered" within minutes.
  - **The owner said so,** instead of assuming the emails were late.
- **Didn't help:**
  - A receiver status of "Enabled" that says nothing about verification.
  - Treating "the action group exists and is linked" as proof that emails arrive.

## Actions

| Action | Type | Owner | Done |
|---|---|---|---|
| Verify the address: Azure portal → Monitor → Alerts → Action groups → `ag-belegfluss-owner` → **Resend**, then enter the new code within 30 minutes | fix | Claude (Resend), owner (code) | 2026-12-03 |
| Send the action group's test notification, and confirm it arrives | detect | Claude | 2026-12-03 |
| Setup guide: verify the action group's email right after the shared apply, then send a test notification | prevent | Claude | 2026-12-03 |
| Runbook: a check list for "the alert fired, but no email came" | detect | Claude | 2026-12-03 |
| After any change to the action group's receivers, send a test notification | prevent | owner | noted |
| If the test email arrives but real alerts don't: a community report on Microsoft Q&A says real alerts can start up to a day after verification. Wait a day, then drill again. | detect | owner | noted |
| Keep the thresholds until real traffic exists (M5c) | detect | owner | noted |

## Evidence

- Metrics `dependencies/failed`, `traces/count` (by `trace/severityLevel`), `requests/failed`, `exceptions/count`
  on dev's Application Insights, 11:00–11:45, 5-minute buckets
- The fired alerts and their history (`AlertCreated`, `ActionsTriggered`, `MonitorConditionChange`) from
  `Microsoft.AlertsManagement/alerts`
- KQL: `AppRequests | where Success == false` showed the one failed job span (`process document`, 11:16:45)
- The activity log: the validator deactivated at 11:09 and activated at 11:17 (dev); the action group saved
  2026-12-02 22:13:56 (shared)
- The owner's mailbox: the verification email from 2026-12-02, and no alert email
- [Microsoft Learn: action groups][ag] (email verification, Resend)
- [Project log](../PROJECT_LOG.md), 2026-12-03; [M5a](../milestones/M5a.md); [alert runbook](../runbooks/alerts.md)

[ag]: https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/action-groups
