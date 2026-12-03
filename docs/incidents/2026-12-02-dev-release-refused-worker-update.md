# 2026-12-02: First M5a release: Azure refused the worker update

- **Status:** resolved (2026-12-03, PR #21)
- **Environment:** dev (prod was skipped)
- **Severity:** none for users. Dev kept running the previous version; the worker and its queue rule were unchanged.
- **Detected by:** the deploy run (Terraform error)

## Summary

The release after merging M5a (PR #20) applied 10 of 11 Terraform changes on dev, then Azure refused the worker
update: its queue rule had no identity. The cause was a workaround from M4a meeting a provider gap. The new code
never reached dev, so M5a's telemetry was not live until the fix.

## Timeline (UTC)

| Time | What happened |
|---|---|
| 2026-12-02 22:38 | The owner merged PR #20. The release run started: tests, build and image scan passed. |
| 22:43–22:47 | Terraform on dev created Application Insights, its role, 4 alerts and the workbook, and updated api, migrate and sweep. |
| 22:47 | The worker update failed: `ContainerAppScaleRuleMissingAuth: Scale rule 'documents-queue' requires authentication but has a missing or invalid 'auth' or 'identity' property.` The run stopped before migrations and image updates; prod was skipped. |
| 2026-12-03 | Read-back: all 4 apps running the previous images, the worker's rule still with its identity. Cause found in the provider source; no upstream fix. |
| 2026-12-03 | The owner chose the fix (ADR-0026). A local `terraform plan` showed the corrected request. |
| 2026-12-03 09:11 | PR #21 merged and deployed: the worker update went through, and the smoke test's new rule check passed. |

## Impact

- **Users:** none. Dev ran the previous version throughout.
- **M5a:** no telemetry from dev until the fix deploys. The monitoring resources existed, empty.
- **Mixed state, harmless:** api, migrate and sweep had the new telemetry settings but the old images, which ignore
  them.

## Cause

- **Direct:** azurerm 5.15 rebuilds a container app's whole template from Terraform's state on every update. The
  worker's queue rule was ignored after creation, so the state held the provider's read-back of it, which has no
  identity field. Azure refuses a queue rule without authentication.
- **Why it was missed:** the M4a workaround was tested for drift (`terraform plan` stayed clean), not for an update
  of the worker. The worker had not changed since its creation, so the first change found it.

## What helped, what didn't

- **Helped:**
  - The pipeline failed fast with a clear error, before migrations or images changed.
  - Prod waits for dev, so it never started.
  - The provider is open source: the update code showed the cause in minutes.
- **Didn't help:** a clean `terraform plan` hid the problem, because ignored attributes never show up in a plan.

## Actions

| Action | Type | Owner | Done |
|---|---|---|---|
| Stop ignoring the worker's queue rule (ADR-0026) | fix | Claude, merged by the owner | 2026-12-03 (PR #21) |
| Smoke test fails if the rule loses its identity or gets a secret | detect | Claude | 2026-12-03 (PR #21) |
| When ignoring an attribute as a workaround, also test an update of that resource, not only the plan | prevent | Claude | noted 2026-12-03 |
| Revisit when azurerm supports an identity on `azure_queue_scale_rule` (upstream #31530) | fix | Claude | open |

## Evidence

- The deploy run for the merge of PR #20 (GitHub Actions, `deploy` workflow, 2026-12-02)
- [ADR-0026](../decisions/0026-terraform-rewrites-worker-queue-rule.md)
- Project log, 2026-12-03
