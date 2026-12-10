# Runbook: the AKS rehearsal (M8)

The rehearsal ([ADR-0036](../decisions/0036-aks-rehearsal-next-to-dev.md)) runs dev's images on AKS next to dev's
Container Apps, against dev's database, storage and queue, as dev's app identity. Prod is not touched.

```
owner: terraform (infra/aks) ──► cluster on/off, reserved IP, identities, roles
GitHub: aks.yml (OIDC, dev's deploy identity) ──► platform.sh ──► Envoy Gateway, cert-manager, Gateway, namespace
                                              └─► deploy.sh ──► the chart (deploy/helm/belegfluss)
browser / k6 ──► https://<host> ──► Envoy ──► /api → api   (validator: only from the worker)
                                                 └► /    → web
queue "documents" ──► KEDA (own identity, read-only) ──► worker 0…3
```

**Cost:** about €0.23 an hour while the cluster exists, and about €0.0046 an hour for the reserved IP. Time box: 20
cluster-hours by 2026-12-18, stop at €6. Check Cost Management before each session (section 6).

## 1. Once (done 2026-12-10)

1. **Providers:** `Microsoft.Compute`, `Microsoft.ContainerService` and `Microsoft.Network` are registered (`az provider
   register`).
2. **Region and node size:** AKS allows no VM size in North Europe for this subscription. The sizes are blocked or
   have quota 0 (ADR-0036). So the cluster and its address are in **Sweden Central**, on `Standard_D4as_v6`, while
   the data stays in North Europe.
3. **Terraform state:** `infra/aks` keeps its state in `tfstate-shared` (key `aks.tfstate`), like the other owner
   stacks. `infra/aks/aks.auto.tfvars` (git-ignored) has `subscription_id` and `name_suffix`
   ([example](../../infra/aks/aks.tfvars.example)).

   ```
   terraform -chdir=infra/aks init -backend-config=storage_account_name=stbelegflusstf<sfx>
   terraform -chdir=infra/aks apply          # cluster_enabled defaults to false
   terraform -chdir=infra/aks output -raw gateway_ip
   ```
4. **The name:** the reserved IP has Azure's free name, `belegfluss-aks-<sfx>.swedencentral.cloudapp.azure.com`
   (`terraform output gateway_host`). The owner has no domain yet; it comes in M10.
5. **GitHub:** the `dev` environment gets the secret `AKS_HOST`, set to that name. It is a secret so that it is masked
   in the public logs:
   `gh secret set AKS_HOST --env dev --body "$(terraform -chdir=infra/aks output -raw gateway_host)"`

## 2. A session

1. **Cost first** (section 6).
2. **Cluster on**, about 6 minutes:
   `terraform -chdir=infra/aks apply -var cluster_enabled=true`
3. **Platform:** GitHub → Actions → aks → `platform` (issuer `staging` the first time, `prod` once that works).
   - **Let's Encrypt's limits:** 5 identical certificates a week, and Azure's free names share one weekly limit per
     registered domain with every Azure customer. If `prod` is refused, run `platform` with `staging` again.
   - **With a staging certificate:** the checks trust Let's Encrypt's test root (pinned in aks.yml), and a browser
     warns.
4. **App:** `deploy` (empty tag = the build dev runs). It installs the chart, waits for every copy, rolls back on
   failure, then runs `smoke-aks.sh`.
5. **Work:** `status`, `smoke`, `rollout`, `canary`, `canary-off`, `hpa` (section 3).
6. **Cluster off at the end:** `terraform -chdir=infra/aks apply -var cluster_enabled=false`
   - This removes the cluster and its node group and keeps the IP, KEDA's identity and the group.
   - **The safety net:** `aks-guard.yml` stops any cluster still running at 23:00. A stopped cluster costs less but
     isn't free (the load balancer and the IPs remain).

**Without local helm or kubectl** (the owner's decision): `az aks command invoke` runs kubectl in the cluster with
your Azure sign-in, for example:
`az aks command invoke -g rg-belegfluss-aks -n aks-belegfluss --command "kubectl get pods -n belegfluss"`

## 3. The demonstrations (aks.yml)

| Action | What happens | Evidence |
|---|---|---|
| `rollout` | k6 sends 40 requests a second for 4 minutes; after 45 s every api and web copy is replaced (a new tag, or a restart) | k6 fails the run on a single failed request |
| `canary` | a second API with the given tag gets `canary-weight` percent of the API traffic; 2 minutes of traffic | the HTTPRoute's weights; App Insights per `application_Version` |
| `canary-off` | all API traffic back to the running release | |
| `hpa` | more CPU per copy (so a second node is needed), a load ramp to 150 iterations a second, then 15 minutes of scale-down | `scaling.log`, HPA and node events |
| worker cutover | section 4 | App Insights: role `aks.belegfluss-worker` |

The artifacts (k6 metrics, scaling logs) hold no addresses.

## 4. Worker cutover (the migration rehearsal)

1. **Pause the Container Apps worker:** it must not take messages from the shared queue. The method is chosen in
   session 1 and recorded here.
2. **Upload** a batch of official XML test invoices in the dev web app, which is signed in as today. XML needs no AI,
   so it costs nothing.
3. **Watch:** KEDA starts the AKS worker (0 → up to 3), the documents get processed, and after 5 quiet minutes the
   worker goes back to 0. Check with `status` or `az aks command invoke … kubectl get scaledobject,pods -n belegfluss`.
4. **Undo the cutover:** resume the Container Apps worker. The next dev release would restore it anyway.

## 5. Cutting prod over (not done; what it would take)

1. Same chart, prod values (prod's identity, storage, database and Key Vault). A cluster for prod, at least 2 nodes
   for the system pool.
2. The worker first (section 4), then web and api behind the prod host, with the DNS switched.
3. Rollback at every step: the Container Apps apps stay deployed until the cluster has run cleanly for a while.

## 6. Cost check

- **Cost Management** (portal), scope: the subscription. Group by resource group: `rg-belegfluss-aks` and the node
  group `MC_rg-belegfluss-aks_aks-belegfluss_swedencentral`. Figures arrive with a delay of up to a day.
- **Stop at €5.5** for M8, which leaves room for that delay under the €6 cap.

## 7. The end of M8

`terraform -chdir=infra/aks destroy`. Then check: `az aks list` and `az network public-ip list -g rg-belegfluss-aks`
show nothing, and the federated credential `aks-belegfluss-backend` is gone from `id-belegfluss-app-dev`.
