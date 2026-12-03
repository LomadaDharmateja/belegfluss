# ADR-0026: Terraform rewrites the worker's queue rule on every apply

- **Status:** Accepted (2026-12-03, with the owner)
- **Date:** 2026-12-03
- **Milestone:** M5a
- **Replaces:** the M4a workaround of setting the worker's queue rule only at creation and ignoring it afterwards
  ([M4a](../milestones/M4a.md), lesson 4). That workaround was never an ADR; it lived in `apps.tf`.

## Context

The worker scales from zero with a KEDA `azure-queue` rule that reads the queue length with the app's managed
identity, not a connection string (ADR-0021).

**The provider gap (azurerm 5.15.0, the newest release on 2026-12-03):**
- The rule is declared as a `custom_scale_rule` with `identity_id`, which Azure accepts.
- Azure stores it in its typed `azureQueue` form. The provider reads that back as `azure_queue_scale_rule`, which has
  no identity field (`helpers/container_apps.go`, `AzureQueueScaleRule`).
- Upstream: feature request
  [hashicorp/terraform-provider-azurerm#31530](https://github.com/hashicorp/terraform-provider-azurerm/issues/31530)
  is open. The fix PR #32098 was closed without merging. Issue #32913 (the same drift) was closed as a duplicate.

**M4a's workaround:** ignore both rule attributes after creation, so `terraform plan` stayed clean.

**Why it broke in M5a (2026-12-02):**
- On any update, the provider sends the whole template, built from Terraform's state (`r_update.go`:
  `ExpandContainerAppTemplate(state.Template, …)` before `CreateOrUpdate`).
- With the rule ignored, the state held the read-back rule without its identity.
- M5a was the first change to the worker since its creation: two telemetry settings. Azure refused the update:
  `ContainerAppScaleRuleMissingAuth`.
- Every future change to the worker would fail the same way. Incident:
  [2026-12-02](../incidents/2026-12-02-dev-release-refused-worker-update.md).

## Options

1. **Stop ignoring the rule (chosen).**
   - Every apply sends the rule from the code, with the identity, as at creation.
   - Change: one `ignore_changes` line.
   - Cost: every `terraform plan` shows the worker as "1 to change", because the rule is rewritten. Azure stores
     the same rule again.
2. **Manage only the worker with the `azapi` provider**, in Azure's own format, which supports the identity.
   - No permanent diff.
   - But it adds a second provider and moves the worker in Terraform state. One app would then be defined
     differently from the other three. About half a day.
3. **Connection-string auth for the scaler.** Rejected: it breaks "keyless everywhere" (ADR-0021).
4. **Set the worker's settings with the Azure CLI in the pipeline.** Rejected: the configuration would be split
   between Terraform and a script.

## Decision

Option 1. The worker's lifecycle ignores only the image, like the other apps.

**A guard for the quiet failure:** the deploy's smoke test (`scripts/deploy/smoke.sh`) fails if the worker's queue
rule has no identity or has a secret. Without the identity, KEDA can't see new documents, and the worker never
wakes up.

## Consequences

- **Worker changes deploy again**, through Terraform, like every other resource.
- **Drift checks:**
  - After every apply, `terraform plan` shows exactly one expected change: the worker's queue rule
    (`- azure_queue_scale_rule`, `+ custom_scale_rule`).
  - Any other change is real drift.
- **Revisit** when the provider supports an identity on `azure_queue_scale_rule` (#31530). Then declare the rule in
  that form, and the diff disappears.
- **Verified before merging:** a local `terraform plan` for dev (2026-12-03) showed the old rule without identity
  removed and the rule with `identity_id` added. Nothing else changed apart from the worker's two new settings.
