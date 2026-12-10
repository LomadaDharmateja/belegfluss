# ADR-0036: AKS as a time-boxed rehearsal next to dev: Envoy Gateway, KEDA with its own identity, helm only in CI

- **Status:** Accepted (2026-12-10). The time box, the cost cap and the address were decided by the owner.
- **Date:** 2026-12-10
- **Milestone:** M8
- **Related:**
  - [ADR-0007](0007-container-apps-first-aks-later.md) (Container Apps first, AKS later, time-boxed)
  - [ADR-0004](0004-jobs-storage-queue-with-db-status.md) (the queue and the worker)
  - [ADR-0005](0005-validator-as-internal-daemon.md) (the validator has no authentication)
  - [ADR-0021](0021-keyless-runtime-shared-free-tier-database.md) (keyless runtime)
  - [ADR-0026](0026-terraform-rewrites-worker-queue-rule.md) (the worker's queue rule)

## Context

- **PLAN.md M8:**
  - **To build:**
    - AKS with Terraform
    - Helm
    - KEDA for the worker and HPA for api/web
    - Workload Identity
    - a NetworkPolicy so that only the worker reaches the validator
    - rolling and canary releases
    - a migration runbook
  - **To show:**
    - the same smoke tests pass
    - a release with zero downtime
    - autoscaling under load
    - recorded costs
  - **At the end:** an ADR on keeping it or tearing it down.
- **Container Apps** costs €0 when idle (everything scales to zero) and includes hostnames and TLS. **An AKS node
  costs money every hour it exists.**
- **The owner's decisions (2026-12-10):**
  1. **Time box and cap:** at most 20 cluster-hours, finished by 2026-12-18, stop at €6.
  2. **Address:** first `aks.<domain>` on the owner's own domain. The same day it turned out there is no domain yet
     (it is bought for M10), so the owner chose **Azure's free name for the reserved IP**
     (`<label>.swedencentral.cloudapp.azure.com`): €0, nothing to do.
  3. **Allowed:** registering `Microsoft.Compute`, `Microsoft.ContainerService` and `Microsoft.Network` on the
     subscription. They weren't registered.
  4. **Not allowed:** no helm or kubelogin installed on the owner's computer, and no extra sign-in address in Entra.
- **Checked facts:**

| Fact | Source |
|---|---|
| The free tier has "Free cluster management", is "Recommended for clusters with fewer than 10 nodes", and has no SLA | [Pricing tiers](https://learn.microsoft.com/azure/aks/free-standard-pricing-tiers) (updated 2026-10-20) |
| System node pools need "at least 4 vCPUs and 4 GB of memory"; "B series VMs aren't supported"; production needs at least two nodes | [System node pools](https://learn.microsoft.com/azure/aks/use-system-pools) (updated 2026-10-20) |
| Microsoft's CLI quickstart creates a cluster with `--node-count 1` | [Quickstart](https://learn.microsoft.com/azure/aks/learn/quick-kubernetes-deploy-cli) (updated 2026-10-20) |
| "AKS defaults to ephemeral OS if possible" (no paid OS disk when the VM's temp disk is big enough) | [Storage concepts](https://learn.microsoft.com/azure/aks/concepts-storage) |
| Network policy: "We recommend using Cilium"; Azure NPM on Linux retires on 2028-09-30 | [Network policies](https://learn.microsoft.com/azure/aks/use-network-policies) (updated 2026-10-20) |
| Workload Identity: a federated credential on a user-assigned identity, the `azure.workload.identity/client-id` annotation, the pod label `azure.workload.identity/use: "true"`, at most 20 federated credentials per identity | [Workload Identity](https://learn.microsoft.com/azure/aks/workload-identity-overview) (updated 2026-10-20) |
| The KEDA add-on authenticates scalers with `TriggerAuthentication` `podIdentity.provider: azure-workload` | [KEDA add-on](https://learn.microsoft.com/azure/aks/keda-about), [KEDA with workload identity](https://learn.microsoft.com/azure/aks/keda-workload-identity) (updated 2026-07-03) |
| ingress-nginx maintenance ended in March 2026; Microsoft patches its NGINX add-on "through November 2026"; AKS "uses Gateway API as the long-term standard" | [Application routing](https://learn.microsoft.com/azure/aks/app-routing) (updated 2026-10-27) |
| The managed Gateway API (Istio-based) uses istiod and gateways with "Min Replicas: 2" by default | [Gateway API implementation](https://learn.microsoft.com/azure/aks/app-routing-gateway-api) (updated 2026-12-01), [Istio scale](https://learn.microsoft.com/azure/aks/istio-scale) |
| Let's Encrypt limits certificates per registered domain. `cloudapp.azure.com` isn't on the public suffix list, so all Azure customers share the limit, and it is reported as exhausted | [Rate limits](https://letsencrypt.org/docs/rate-limits/), [public suffix list](https://publicsuffix.org/list/public_suffix_list.dat) (checked 2026-12-10), [community thread](https://community.letsencrypt.org/t/rate-limit-issue-with-cloudapp-azure-com/217156) |

- **Prices** (Azure Retail Prices API, EUR, Sweden Central, read 2026-12-10):

| Item | €/hour |
|---|---:|
| `Standard_D4as_v6` node (4 vCPU, 16 GiB, no temp disk) | 0.1768 |
| Its managed OS disk, Premium SSD P6 (64 GiB, €10.234 a month) | 0.0140 |
| Standard Load Balancer (included rules) | 0.0228 |
| Standard public IPv4, each (AKS outbound, reserved gateway address) | 0.0046 |
| AKS control plane, free tier | 0 |
| **One running cluster** | **about 0.22** |

- **The subscription's VM quota** (`az vm list-usage`, North Europe, after registering the providers, 2026-12-10):
  - 10 vCPUs for the region in total
  - **0 for the DADSv5 and DASv5 families** (the first choice was `Standard_D4ads_v5` at €0.2097 an hour)
  - 10 for many newer families, among them Dasv7
  - So the first choice was `Standard_D4as_v7`. **AKS refused it**: "The VM size of Standard_D4as_v7 is not allowed in
    your subscription in location 'northeurope'".
  - **The sizes AKS offered instead** were all blocked when checked with `az vm list-skus`: either
    `NotAvailableForSubscription` or a family quota of 0. So no AKS node can run in North Europe for this
    subscription now.
  - **Other EU regions** (`az vm list-skus` plus `az vm list-usage`, 4-vCPU D sizes without restrictions, with quota):

    | Region | Usable sizes |
    |---|---|
    | Germany West Central | none |
    | France Central | none |
    | West Europe | only Intel v7 |
    | Sweden Central | 20 (Dasv6, Dasv7, Dsv6, …), quota 10 |

- **So the cluster runs in Sweden Central** on `Standard_D4as_v6`.
  - The data (database, storage, queue) stays in North Europe. Both regions are in the EU.
  - Every database call crosses regions: a few milliseconds more, fine for a rehearsal.
  - The node has no temp disk, so its OS disk is a managed disk.
  - Two nodes (8 vCPUs) fit in the quota.

## Options

**What the cluster serves:**

| Option | For | Against |
|---|---|---|
| **A rehearsal next to dev, on dev's data** | Same database, storage, queue and identity as dev: no new data roles. The worker cutover is a real migration step, done one component at a time | Two runtimes share dev's data, so a cutover needs care |
| A separate environment with its own data | Fully isolated | More Terraform; no migration story; new roles for a short experiment |
| Move prod | The real thing | About €175 a month always on, against €0 idle today |

**Ingress:**

| Option | For | Against |
|---|---|---|
| **Envoy Gateway (Gateway API) through Helm** | The Gateway API standard; light (one controller and one proxy); cert-manager integration documented | We install and patch it ourselves |
| Managed Gateway API (Istio-based) | Microsoft patches it | 2 istiod and 2 gateway copies by default: too heavy for one node |
| Application routing (NGINX) | Was the easy path | Retired: patches ended in November 2026 |
| Application Gateway for Containers | Managed L7 load balancer | An extra hourly charge |

**TLS:**

| Option | For | Against |
|---|---|---|
| **Azure's free `*.cloudapp.azure.com` name, with Let's Encrypt through cert-manager (chosen)** | €0, nothing for the owner to do | A shared, often exhausted limit: if the trusted certificate is refused, the staging one is used |
| The owner's own domain, with Let's Encrypt | Trusted HTTPS; the limit is ours alone | There is no domain yet. It is bought for M10, after the DPMA name check (risk L7) |
| Certificates from Key Vault | Microsoft's integration | Still needs our own certificate and domain |

**KEDA's identity:**

| Option | For | Against |
|---|---|---|
| **Its own identity, with read-only queue access** | Least privilege: KEDA only counts messages | One more identity and federated credential |
| The app identity (as on Container Apps) | Nothing new | KEDA could also read blobs and the database |

## Decision

1. **AKS runs as a rehearsal next to dev.** Prod and dev's Container Apps stay unchanged.
   - **The same images and settings as dev,** run as the dev app identity through Workload Identity.
   - **The worker cutover:**
     - pause the Container Apps worker
     - the AKS worker takes dev's `documents` queue
     - then reverse the cutover
2. **The cluster (`infra/aks`, applied locally by the owner's login, own state):**
   - **Tier and node:** free tier, in Sweden Central. One `Standard_D4as_v6` node with a 64 GiB managed OS disk; the
     autoscaler may add a second.
   - **Networking:** Azure CNI overlay with Cilium.
   - **Access:** OIDC issuer and Workload Identity; Entra sign-in with Azure RBAC; local accounts off.
   - **Add-ons and upgrades:** KEDA add-on on; Container Insights off; the Kubernetes version pinned for the time box.
   - **The `cluster_enabled` switch** removes the cluster after each session and keeps the reserved IP and its name.
3. **Platform layer:**
   - **Envoy Gateway:** one `Gateway`, with HTTP redirected to HTTPS.
   - **cert-manager:** Let's Encrypt, staging first, then the trusted one.
   - **If the trusted certificate is refused** (the shared limit), the staging certificate stays. HTTPS still works
     end to end. aks.yml's checks then trust Let's Encrypt's test root, pinned by checksum, and a browser would warn.
   - **The namespace:** Pod Security `restricted`, default-deny ingress.
4. **One Helm chart** (`deploy/helm/belegfluss`), with values per component:
   - **api and web:** HPA, a PDB, and rolling releases with `maxUnavailable: 0`.
   - **validator:** ClusterIP only.
   - **worker:** a KEDA `ScaledObject` from 0 to 3.
   - **Jobs:** sweep as a CronJob, and migrate as a pre-upgrade hook Job.
   - **Routing:** one HTTPRoute (`/` to web, `/api` to api), plus canary weights.
   - **Network:** NetworkPolicies, so that only the worker reaches the validator.
5. **KEDA gets its own identity,** with **Storage Queue Data Reader** on dev's storage account.
6. **helm and kubectl run only in GitHub Actions** (`aks.yml`, OIDC as dev's deploy identity) **or through
   `az aks command invoke`.**
   - The deploy identity is cluster admin of this temporary cluster only, and it may stop it.
   - The nightly `aks-guard.yml` stops a cluster that is still running.

## Consequences

- **Cost:** about €4.7 expected, stop at €6. After M8: €0, because everything is destroyed. The chart, the Terraform
  and the runbook stay in git to rebuild it.
- **What we lose against Container Apps** (input for the keep-or-tear-down ADR):
  - We pay for an idle node.
  - We bring our own hostname and certificate.
  - We patch Envoy Gateway and cert-manager ourselves.
- **What we gain:**
  - **Per-app network isolation:** the validator is reachable only from the worker. Container Apps can only make it
    internal to the environment.
  - **Least privilege for KEDA.**
  - **Canary releases by weight** at the routing layer.
- **Limits of the rehearsal:**
  - **Resilience:** one node, no SLA, no zones.
  - **Sign-in:** no browser sign-in on the AKS host (decision 4).
  - **Network:** NetworkPolicy covers incoming traffic only. Restricting outbound traffic by name needs a paid Cilium
    feature.
  - **Speed:** feedback is slower, because helm runs only in CI.
- **Found in session 1 (2026-12-10):**
  - ✅ **One node is accepted.** Azure created the cluster with a single `Standard_D4as_v6` system node, in 5 min
    30 s (Kubernetes 1.36.6).
  - ✅ **A trusted certificate on Azure's free name:** Let's Encrypt (prod) issued it for the `cloudapp.azure.com`
    host. The shared limit didn't block it. `curl` verifies it, and plain HTTP redirects with a 301.
  - **AKS's admissions enforcer** changes cert-manager's webhook, and Helm 4's server-side apply then reported a
    conflict on the second `platform` run. `platform.sh` now leaves a chart at its pinned version alone (PR #49).
  - **The nightly guard didn't run:** its 22:00 UTC schedule never started. GitHub warns that scheduled runs at the
    start of an hour may be delayed or dropped under load.
    - I stopped the cluster myself at 23:16 UTC.
    - The guard now runs three times a night, off the full hour.
  - **Still open:** whether Storage Queue Data Reader is enough for KEDA's message count.
