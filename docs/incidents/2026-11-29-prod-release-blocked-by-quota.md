# 2026-11-29: First prod release blocked by a Container Apps quota

- **Status:** resolved (2026-12-03: quota raised, prod deployed)
- **Environment:** prod (new)
- **Severity:** none for users. There were no prod users yet, and dev, the live demo, kept running.
- **Detected by:** the deploy run (Terraform error)

## Summary

The first prod release created 11 of 17 resources and then failed: the subscription may have only one Container
Apps environment, and dev's uses it. A move to another region, recommended without testing the limit first, failed
the same way and cost a second release and two PRs. The design was restored, and a quota request is open.

## Timeline (UTC)

| Time (2026-11-29) | What happened |
|---|---|
| Morning | PR #15 merged (prod in the pipeline). The deploy run failed at startup: the caller jobs lacked `id-token: write`. Fixed in PR #16. |
| Then | dev deployed through the reusable workflow. The owner approved prod. Terraform created storage, logs and prod's Azure OpenAI account, then failed: `MaxNumberOfRegionalEnvironmentsInSubExceeded` ("cannot have more than 1 Container App Environments in North Europe"). |
| Then | The usage API showed a limit of 1 per EU region. An automatic quota increase to 2 (Microsoft.Quota) returned `ContactSupport`. |
| Then | Recommended and merged: prod's apps in Germany West Central (PR #17). The owner approved the next release. |
| Then | The second prod release failed: `MaxNumberOfGlobalEnvironmentsInSubExceeded`. The limit is for the whole subscription. |
| Then | PR #18 reverted the region change. The owner chose a support ticket and kept the design; waiting prod deployments are rejected. |
| 22:17 | Quota request filed (free Basic support, severity C): Managed Environment Count, North Europe, 1 → 2. |
| 2026-11-30 | A Microsoft support engineer passed the request to the internal approval team. |
| by 2026-12-03 | Granted: the usage API shows a limit of 20 environments in North Europe. Noticed when a prod run, approved by mistake, created the environment ([incident](2026-12-03-prod-approved-by-mistake.md)). |
| 2026-12-03 10:50 | Prod deployed deliberately; read-backs and walkthrough passed ([M4b](../milestones/M4b.md)). |

## Impact

- **Prod was not live for four days** (2026-11-29 to 2026-12-03). M4b's acceptance waited.
- **Dev stays the demo.**
- 11 prod resources exist idle, at about €0.
- Two failed releases and two extra PRs (#17, #18).

## Cause

- **Direct:** a new pay-as-you-go subscription allows one Container Apps environment in total. The documented
  default is higher, and Terraform's plan cannot see the limit.
- **Why the workaround failed:** the region change was recommended from the per-region usage API. That API, and
  Microsoft.Quota, show only per-region items, never the global limit. An unexplained "1" was assumed to be
  regional, and the assumption was not tested before it was recommended.

## What helped, what didn't

- **Helped:**
  - The pipeline failed fast with a clear error.
  - Per-environment locks kept dev deploying while prod waited.
  - The approval gate meant nothing reached prod without the owner.
- **Didn't help:** the usage and quota APIs, which hid the global limit.

## Actions

| Action | Type | Owner | Done |
|---|---|---|---|
| Quota request for 2 environments in North Europe | fix | owner (filed by Claude at the owner's request) | granted by 2026-12-03 |
| Treat an unexplained limit of 1 as possibly subscription-wide; test creation once before recommending a workaround | prevent | Claude | noted 2026-11-29 |
| Fallback if refused: prod's apps in dev's environment (ADR-0024) | fix | owner decides | not needed |
| Prod release after the quota: re-run the deploy, then the M4b read-backs | fix | Claude + owner | 2026-12-03 |

## Evidence

- Project log, 2026-11-29 and 2026-12-02 entries
- [ADR-0024](../decisions/0024-prod-own-sign-in-and-ai-shared-server.md)
- PRs #15–#18
