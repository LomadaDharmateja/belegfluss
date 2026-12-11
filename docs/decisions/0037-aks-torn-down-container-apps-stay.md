# ADR-0037: AKS is torn down after the rehearsal; dev and prod stay on Container Apps

- **Status:** Accepted (2026-12-11), from the measured rehearsal. The owner can reopen it (conditions below).
- **Date:** 2026-12-11
- **Milestone:** M8
- **Related:**
  - [ADR-0007](0007-container-apps-first-aks-later.md) (Container Apps first; AKS later, with a decision on keeping it)
  - [ADR-0036](0036-aks-rehearsal-next-to-dev.md) (the rehearsal's design)

## Context

- **ADR-0007** asked for a keep-or-tear-down decision after M8, "based on measured cost and operations effort".
- **The rehearsal** ran dev's images, settings, data and identity on AKS next to dev's Container Apps. Evidence is in
  [docs/milestones/m8/](../milestones/m8/) and [M8.md](../milestones/M8.md).

| | Container Apps (today) | AKS (measured in M8) |
|---|---|---|
| **Idle cost** | €0: everything scales to zero | about €0.22 an hour for one node, its OS disk, the load balancer and two IPs: **about €160 a month** |
| **First request after a quiet period** | 20–30 s (cold start, M4a) | about 1 s: the copies are always running |
| **Release without downtime** | one revision replaces the other | **0 failed of 9,602 requests** while every api and web copy was replaced (69 s) |
| **Canary** | possible with revision weights | HTTPRoute weights: **360 / 40 requests = 90 / 10**, counted per version in App Insights |
| **Scaling under load** | KEDA built in, per app | HPA web 2 → 6, a **second node in about 70 s**, removed again after the load; 154,198 requests, 0 failed |
| **Worker on the queue** | KEDA built in | KEDA add-on, its own read-only identity: 0 → 3 copies in 13 s, back to 0 after 5 quiet minutes |
| **Who reaches the validator** | anything inside the environment | **only the worker** (NetworkPolicy, tried for real by the smoke test) |
| **TLS and hostnames** | built in | cert-manager, Let's Encrypt, a reserved IP: ours to run |
| **What we patch** | nothing below the app | Envoy Gateway, cert-manager, the Kubernetes version, node images |
| **Getting capacity** | worked after the environment quota was raised (M4b) | North Europe allowed **no** VM size for this subscription; the cluster ran in Sweden Central |

## Options

| Option | For | Against |
|---|---|---|
| **Tear AKS down; keep the chart, the Terraform and the workflows** | €0 a month; rebuilt from git in about 12 minutes (measured) | No running Kubernetes to show live; a demo needs a rebuild first |
| Keep AKS for dev, alongside Container Apps | Always ready to show | About €160 a month, more than ten times the project's whole budget; two runtimes to keep patched |
| Move prod to AKS | One runtime, Kubernetes skills in daily use | Production needs at least 2 system nodes and the Standard tier (SLA): several hundred euros a month for a pilot without users; cold starts aren't a problem worth that money |
| Keep the cluster stopped between demos | Faster start (about 6 minutes) | The load balancer, the IPs and the disk still cost money while stopped; the time box ends either way |

## Decision

1. **AKS is torn down** (`terraform destroy` on `infra/aks`):
   - the cluster
   - the reserved IP
   - KEDA's identity and its role
   - the federated credential on dev's app identity
2. **Kept in git, so that a rebuild is one apply and two workflow runs** ([runbook](../runbooks/aks.md)):
   - the chart, with its 50 tests in CI on every change
   - `infra/aks`
   - `aks.yml` and the platform script
   - the smoke tests
3. **Dev and prod stay on Container Apps.**
4. **Reopen when one of these holds:**
   - Steady traffic makes an always-on node cheaper than Container Apps' per-second billing.
   - The product needs something Container Apps can't give: per-app network isolation for a component with real
     users, sidecars, or a self-hosted model on a GPU node pool.
   - A customer or an employer's platform requires Kubernetes.

## Consequences

- **Cost:** €0 a month again. M8 cost is in [COSTS.md](../COSTS.md).
- **The Kubernetes skills stay demonstrable** without a running cluster:
  - the chart and its tests
  - the evidence files
  - the runbook
  - a rebuild in about 12 minutes
- **One finding feeds back into Container Apps:** the validator is reachable from anything inside the Container Apps
  environment. Only Kubernetes gave per-app isolation here. It is listed for M9's security review.
- **`aks-guard.yml` stays.** It finds no cluster and does nothing until a rebuild.
