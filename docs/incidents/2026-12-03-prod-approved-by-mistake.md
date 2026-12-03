# 2026-12-03: Prod approved by mistake, cancelled mid-apply

- **Status:** resolved (2026-12-03)
- **Environment:** prod
- **Severity:** none for users. Prod had no users and no apps yet, and no data was at risk.
- **Detected by:** the owner, right after clicking

## Summary

A release meant to stop at prod was approved by mistake and then cancelled while Terraform was applying. The
cancelled run left prod's Terraform state locked, and Azure finished 5 resources that the state didn't record. The
lock was removed and the 5 resources imported. A later, deliberate release deployed prod, and that release also
showed that the quota had been raised in the meantime.

## Timeline (UTC)

| Time | What happened |
|---|---|
| 10:35 | The release for PR #23 reached prod. The owner meant to reject it and approved it instead. |
| 10:36 | Terraform planned 14 additions and started them. Application Insights, the workbook and the telemetry role finished; the state was last written at 10:36:50. |
| 10:37 | The owner cancelled the run. The Container Apps environment and the 4 alerts were still being created. |
| about 10:40 | Read-back: Azure had finished the environment and the 4 alerts; the state still held the run's lock. The environment's creation showed that the quota was now 20. |
| about 10:41–10:45 | With the owner's OK: `terraform force-unlock` with the lock's ID, `terraform import` of the environment and the 4 alerts, then a read-only plan: 6 to add (apps and jobs), 0 to change, 0 to destroy. |
| 10:46 | The prod job was re-run, and the owner approved it deliberately. |
| 10:50 | Prod deployed: 6 added, migration and smoke test passed. |

## Impact

- **Users:** none.
- **Cost:** none beyond the planned resources. The environment and alerts were going to exist anyway.
- **Time:** about 10 minutes of repair.

## Cause

- **Direct:** the GitHub "Review deployments" dialog has approve and reject next to each other, and one click
  decides. The owner is the only reviewer, so nobody else could catch it.
- **Why it left a mess:**
  - Cancelling a run stops Terraform but not Azure: requests already sent finish anyway.
  - Terraform saves its state only now and then during an apply, and it can't release its lock when it is killed.

## What helped, what didn't

- **Helped:**
  - The owner said so right away.
  - The lock's metadata named the cancelled run, so it was clearly safe to remove.
  - `terraform import` and a read-only plan showed exactly what was left.
- **Didn't help:** the earlier habit of rejecting waiting prod runs. It made "approve" an unusual click, so the
  wrong one was easy to hit.

## Actions

| Action | Type | Owner | Done |
|---|---|---|---|
| Unlock prod's state, import the 5 resources, check with a plan | fix | Claude, with the owner's OK | 2026-12-03 |
| Deliberate prod release | fix | owner | 2026-12-03 |
| If a prod run is approved by mistake, let it finish or fail instead of cancelling it mid-apply. A finished run leaves no lock and no orphans, and it deploys only images dev already tested; if needed, re-run the previous release to go back. | prevent | owner | noted |
| Consider a wait timer on the `prod` environment, so a wrong approval can still be rejected before anything runs | prevent | owner decides | open |

## Evidence

- Deploy run for PR #23 (approval, cancelled and re-run prod job)
- Project log, 2026-12-03
- [M4b](../milestones/M4b.md)
