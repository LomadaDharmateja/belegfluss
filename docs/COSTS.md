# Costs

**Policy (agreed 2026-11-23):**
- Free tiers first.
- Paid services are used where they clearly add value, e.g. Azure OpenAI for extraction, or a larger model where
  accuracy needs it.
- Every paid resource is estimated here (Azure pricing calculator) and the estimate is shared **before** the
  resource is created. The measured cost is added afterwards.

| Milestone | Resource | Estimate (€/month) | Measured (€/month) | Evidence |
|---|---|---|---|---|
| M0 | none (local Docker, public downloads) | 0 | 0 | No cloud resources created |
| M1 | Azure subscription (pay-as-you-go, no monthly fee) + Entra External ID tenant "Belegfluss Dev" (free for the first 50,000 monthly active users) | 0 | 0.00 | Portal, 2026-11-24: subscription current cost €0.00; budget "belegfluss" evaluated spend €0.00 |
| M2a | none (validator, worker, queue run locally in Docker) | 0 | 0 | No Azure resource created |

**Budget alert (since M1):** €10 per month on the subscription, alerts by email at 50 % and 100 % of actual cost and
at 100 % of forecast cost. Checked in the portal on 2026-11-24. Azure for Students was not used: it restricts
regions, and Cost Management lists it as unsupported (reasons in
[docs/setup/entra-external-id.md](setup/entra-external-id.md)).

## Whole-project budget: careful path (agreed 2026-11-25)

- **Target: about €12–15 for the whole project**, including ≈ €3.20 already spent on AI calls in M2b/M3.
- The €10 budget is a **monthly alert**, not a limit: the pay-as-you-go subscription has no spending limit.
- **Choices that keep it there:**
  - M4: free-tier database and registry; everything scales to zero.
  - M5: no custom domain unless it is needed; monitoring within free amounts, uptime probe from GitHub (M5a).
  - M6: n8n scales to zero and wakes on a webhook (ADR-0030), not always on.
  - M7: fine-tuning and the comparison on free GPUs (Kaggle); Azure about €0.19 (below).
  - M8: AKS for about 4 cluster-hours over two sessions, then deleted (below).
  - M9: load test and DAST from GitHub; the restore drill on the free tier (below).
  - M10: one domain at the registrar; everything else free (below).

## M10: the domain and the launch (2026-12-14)

- **The estimate (M10 plan):** about €5, the domain only.
- **Paid:**
  - **`invoklar.de` at INWX: €5.97 for the first year** (€5.02 + €0.95 VAT), €4.65 a year after that (INWX's price
    page and order, 2026-12-14).
  - Paid from the INWX account balance, which the owner topped up; not an Azure cost.
  - The M6a estimate (€4.71) was for a different registrar price list. INWX's own price was higher.
- **Free:**
  - the managed certificate for `app.invoklar.de` (Container Apps)
  - Mailgun Free, without a card: 100 emails a day and 1 route
  - the Email service domain `mail.invoklar.de`; sending costs about €0.0002 per email (M6b estimate, below)
  - n8n on prod scales to zero, like dev's
- **The project so far is about €10.2** of the €12–15 careful-path budget: €4.26 of Azure (Cost Management, to
  2026-12-12) plus the domain. Azure since 2026-12-12 is still to be read (Azure reports with a lag).

## M9: hardening (2026-12-11)

- **The estimate (M9 plan):** under €0.50.
- **What it used:**
  - **GitHub Actions:** ZAP, k6 and the tests (public repository, free).
  - **The restore drill:** a temporary B1ms server for about 15 minutes, covered by the free 750 hours a month,
    plus its storage for that time: about €0.01.
  - **Five load test runs** against dev's Container Apps, about 27,000 requests each, mostly within the free
    monthly grant.
- **Cost Management on 2026-12-12** (actual cost):
  - `rg-belegfluss-dev`: €0.0029 on 2026-12-11, the day of the drill and the load tests
  - `rg-belegfluss-prod`: €0.0012 that day
  - **So M9 cost under €0.01.**
- **No new running resources:** the drill's server and its role are deleted. Private networking was not bought
  ([ADR-0039](decisions/0039-network-exposure-accepted-until-paying-users.md)).

## M8: the AKS rehearsal (2026-12-10 to 2026-12-11)

- **The estimate and cap (owner, 2026-12-10):**
  - at most 20 cluster-hours, stop at €6
  - about €0.22 an hour while a cluster exists
  - Prices: Retail Prices API, EUR, Sweden Central ([ADR-0036](decisions/0036-aks-rehearsal-next-to-dev.md))
- **Used: about 4.1 cluster-hours.**
  - 21:40–23:16 UTC on 2026-12-10 (stopped overnight)
  - 06:24–08:36 UTC on 2026-12-11, plus a second node for about 25 minutes during the autoscaling demo
  - 08:37–08:55 UTC, the rebuild test
- **Calculated from those hours and the price list: about €1.40.**

| Item | Calculation | € |
|---|---|---:|
| Nodes | about 4.5 node-hours × €0.1768 | 0.80 |
| OS disks | running and stopped, about 12 h × €0.0140 | 0.17 |
| Load balancer | while a cluster existed (also stopped), about 11 h × €0.0228 | 0.25 |
| Public IPs | the outbound one 11 h, the reserved gateway one about 25 h, × €0.0046 | 0.17 |
| **Total** | | **about 1.40** |

- **Cost Management on 2026-12-12** (actual cost, with both days complete):

  | Resource group | 2026-12-10 | 2026-12-11 | € |
  |---|---:|---:|---:|
  | The node group (`mc_rg-belegfluss-aks_…`) | 0.28 | 0.53 | 0.81 |
  | `rg-belegfluss-aks` (the IP and KEDA's identity) | 0.07 | 0.05 | 0.12 |
  | **M8 actual** | | | **0.93** |

  - **The actual is lower than the €1.40 calculated.** The calculation charged list prices for every hour a cluster
    existed, including the stopped hours, so it was deliberately on the high side. I didn't break the bill down by
    meter: the cost API answered "too many requests". The resource-group totals above are what Azure charged.
  - An earlier reading (2026-12-11, 09:00 UTC) showed €0.38, because Azure reports with a lag.
- **After M8:** €0. `terraform destroy` removed the cluster, the IP and KEDA's identity
  ([ADR-0037](decisions/0037-aks-torn-down-container-apps-stay.md)).
- **The project so far is €4.26** of the €12–15 careful-path budget (Cost Management, 2026-11-01 to 2026-12-12):
  - AI tokens (`rg-belegfluss-ai-dev`): €3.28
  - M8's AKS: €0.93
  - dev, prod and Terraform state together: €0.04
- **What keeping AKS would cost:** about €160 a month for one idle node (€0.2228 × 730 h).

## M7: fine-tuning and the comparison (2026-12-07 to 2026-12-10)

- **The estimate (shared 2026-12-07 in the plan and in
  [ADR-0033](decisions/0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md)):** about €2.5–5, with a cap of €5.
  Most of it was 1.5–3 hours of an Azure serverless T4 at up to $1.64 an hour.
- **What happened:** the subscription has no serverless GPU quota, so the T4 part ran on Kaggle instead
  ([ADR-0034](decisions/0034-comparison-on-kaggle-no-azure-gpu-quota.md)).
- **Free:**
  - **On Kaggle:** the spike, training (135 min), validation and the comparison (about 80 min), all on its free T4
    GPUs.
  - **The public model on Hugging Face.**
  - **The GPU environment** in Sweden Central, which existed for a few hours without an app and costs nothing on its
    own.
- **Paid:** `gpt-5.4-mini` on the 47 unseen documents, **$0.21 (about €0.19)**. That is the reported tokens times the
  list price, in `eval/recordings/2026-12-09-azure-unseen-p97843178`.
- **Cost Management, 2026-11-01 to 2026-12-10** (actual cost):
  - **€3.13 in total:** Foundry Models €3.10, Storage €0.03, Key Vault and Email under €0.01; Container Apps,
    PostgreSQL, the registry and monitoring €0.
  - The 2026-12-09 run isn't in it yet (the lag), so expect about €3.3.
- **The project so far is about €3.3** of the €12–15 careful-path budget.
- **What the open model would cost to run** on an Azure T4 (calculated, not billed):
  - at 1,000 documents a month, about $14 against $5.40 for `gpt-5.4-mini`
  - the table for 100 to 10,000 documents is in [m7-comparison.md](../eval/reports/m7-comparison.md)
  - It isn't used ([ADR-0035](decisions/0035-open-model-not-in-prod.md)).

## Estimate for M5a: monitoring (shared 2026-12-02, before anything is created)

Prices from the [Azure Retail Prices API](https://prices.azure.com/api/retail/prices), EUR, North Europe, read
2026-12-02. Details in [ADR-0025](decisions/0025-telemetry-opentelemetry-keyless-no-key-vault-yet.md).

| Resource | Price | Planned use | €/month |
|---|---|---|---|
| Application Insights (workspace-based) | Data billed as Log Analytics ingestion: first 5 GB a month free | Shares each workspace's daily cap of 0.08 GB | 0 |
| Metric alert rules | €0.0912 per monitored time series a month, **first 10 free** | 4 rules × 2 environments = 8 time series | 0 |
| Action group, email notifications | €0 | 1 group, email only | 0 |
| Workbook | free | 1 per environment | 0 |
| Uptime probe (GitHub Actions) | free in a public repository | every 6 hours | 0 |
| **Not chosen:** standard availability test | €0.0005 per run | Default every 5 min from 5 recommended locations ≈ 43,200 runs | ≈ 21.60 |
| **Not chosen:** log search alert | €0.4558 per rule at 15 minutes | — | 0.46 each |

**Total: about €0 a month.**
- **Compute:** the probe wakes web and API 4 times a day for about 5 minutes each (the cooldown). That is about
  27,000 vCPU-s and 54,000 GiB-s a month, roughly 15 % of the monthly free grant (180,000 vCPU-s, 360,000 GiB-s).
- **If the daily log cap is reached,** telemetry pauses for the rest of the day. That loses data, not money.

## Estimate for M6a: invoices by email (shared 2026-12-07, before anything is created)

Prices from the [Azure Retail Prices API](https://prices.azure.com/api/retail/prices), EUR, North Europe, read
2026-12-07. Details in [ADR-0030](decisions/0030-n8n-headless-workflows-from-git-key-vault.md).

| Resource | Price | Planned use | €/month |
|---|---|---|---|
| Container app `automation` (n8n), 0.75 vCPU / 1.5 GiB, min 0 | active vCPU €0.000022/s; idle vCPU and memory €0.000003/s; inside the free grant | wakes per email for about 15 minutes (the cooldown): about 700 vCPU-s and 1,350 GiB-s each | 0 within the free grant |
| Key Vault (Standard) | €0.0273 per 10,000 operations, no fixed fee | Container Apps reads 2 secrets per app start and refresh | ≈ 0 |
| Mailgun Free, EU region | $0 | 1 inbound route, up to 100 emails a day | 0 |
| **The owner's decision (2026-12-07: buy, bind in M10):** a mail domain | INWX .de: €4.71 in year 1, €3.60 a year after | needed only for real forwarding | ≈ 0.40 |
| **Not chosen:** n8n always on, per environment | idle rates around the clock | 0.5–0.75 vCPU | ≈ 4–6 |
| **Not chosen:** Azure Communication Services email with an Azure-managed domain | €0.0002 per email | outbound only, 10 emails an hour, no increase possible | — |

**Total: about €0 a month for Azure.** The domain, if bought, adds about €4.71 once in the first year.

## Estimate for M6b: emails out (shared 2026-12-07 in the plan, before anything was created)

Prices from the [Azure Retail Prices API](https://prices.azure.com/api/retail/prices), service "Email", EUR, read
2026-12-07. Details in [ADR-0032](decisions/0032-email-out-azure-communication-services.md).

| Resource | Price | Planned use | €/month |
|---|---|---|---|
| Communication Service + Email Communication Service, Azure-managed domain | no fixed fee | 1 each per environment | 0 |
| Emails sent | €0.0002 per email, plus €0.0001 per MB | confirmations, a note a day at most per member, a link a month per organisation | ≈ 0 |
| The sweep job | already runs every 15 minutes (M4a) | sending adds a few seconds when something is due | 0 |
| **Later (M10):** a custom sender domain | no Azure fee; the domain is the one bought for M6a | — | 0 |

**Total: about €0 a month.** Even 1,000 emails a month would cost €0.20.

## M6b: what was created and measured (2026-12-07)

- **Created, per environment:** the Email Communication Service with its Azure-managed domain, the Communication
  Service, and one role assignment. No fixed charge.
- **Emails sent on dev:** one in the spike, then 4 in the dev check (2 confirmations, 1 note, 1 link).
- **AI:** one official test PDF read on dev, about a cent.
- **Cost Management, 2026-11-01 to 2026-12-07** (actual cost, by service; it lags 1–2 days):

  | Service | € |
  |---|---|
  | Foundry Models (Azure OpenAI tokens, mostly M2b/M3) | 3.09 |
  | Storage | 0.02 |
  | Key Vault | 0.0005 |
  | Email | 0.0002 |
  | PostgreSQL, registry, Container Apps, Log Analytics, Monitor, Entra, bandwidth | 0.00 (free offers) |
  | **Total** | **≈ 3.11** |

- **The project so far is about €3.11** of the €12–15 careful-path budget.

## M6a: what was created and measured (2026-12-07)

- **Created:**
  - per environment: a Key Vault (Standard) and the identity `id-belegfluss-automation-<env>`, with its role
    assignments (no charge)
  - on dev only: the app `automation` (n8n). Prod stays without it until the mail domain is bound (M10).
- **The wake time per email was measured on dev:**
  - about 1 minute to start (89.8 s to the first answer with the API also asleep)
  - then the 15-minute cooldown
- **So about 720 vCPU-s and 1,440 GiB-s per wake.** The monthly free grant (180,000 vCPU-s and 360,000 GiB-s per
  subscription) covers about 250 wakes, before the other apps' use.
- **Registry:** 3.6 GB used of the 100 GB the Standard tier includes. New n8n images share their large base layers.
- **Domain:** not bought yet. The owner buys it and binds it in M10.
- **Actual charges:** Cost Management lags 1–2 days, so they're read at the start of M6b. The expectation is €0
  beyond the AI calls of the dev check: one official test PDF, about a cent.

## M5b: data rights and legal pages (2026-12-04)

- **No new Azure resource:** three settings on the `web` app (the Impressum) and one table in the existing database.
  **€0 a month.**
- **The dev walkthrough** read one synthetic PDF with AI, a cent or less (M3 measured $0.0054 per document).

## Budget alerts tested (M4b, checked 2026-12-02)

- **Actual-cost alert:**
  - Setup: a temporary €1 budget on the AI resource group, alert at 100 % of actual cost.
  - Result: Azure generated the alert on 2026-11-29 at 07:23 UTC (evaluated: €3.07), and the email arrived in the
    owner's mailbox.
  - The temporary budget was deleted on 2026-12-02.
- **Forecast alert, from the real €10 budget:**
  - Sent on 2026-12-01: "forecasted to reach 11,92 €".
  - The actual daily costs (Cost Management query, 2026-11-20 to 12-02) were €3.05 on 2026-11-25 (Azure OpenAI)
    and under €0.01 on every other day.
  - The forecast extrapolates one expensive day of a short history. It shows that forecast alerts work too.

## M4b measured (2026-12-03)

Cost Management query (actual cost, 2026-11-01 to 2026-12-03, by resource group and service; today's cost still
lags):

| Resource group | Service | € |
|---|---|---|
| `rg-belegfluss-ai-dev` | Azure OpenAI tokens (M2b/M3 evaluation runs, almost all on 2026-11-25) | 3.07 |
| `rg-belegfluss-dev` | Storage | 0.01 |
| `rg-belegfluss-tfstate` | Storage | < 0.01 |
| `rg-belegfluss-prod`, `-shared`, `-identity`, `-dev` | Storage, registry, PostgreSQL, Entra, Log Analytics, Azure Monitor | 0.00 |
| **Total** | | **3.08** |

- **Every day except 2026-11-25:** about €0.001 (storage).
- **Container Apps:** no meter at all, so usage is inside the free grant.
- **Prod's first day:** €0 so far. Its AI account is pay per token: about $0.004 per PDF read in the prod
  walkthrough (2,090 input and 404 output tokens).
- **Monthly run rate idle:** about €0.03 plus AI per document. Well inside the careful path (about €12–15 for the
  whole project).

## M4a measured (2026-11-26)

- **Created after the owner's yes:**
  - bootstrap: resource groups, state storage, deploy identity
  - shared: registry Standard and PostgreSQL B1ms, both under the 12-month free offer; app identity
  - dev: Container Apps environment, 4 apps, 2 jobs, storage, Log Analytics
- **Failed creation attempts** in three regions (see ADR-0021) left nothing behind: checked with `az resource
  list`.
- **AI calls in M4a:** one synthetic PDF in the dev walkthrough, about $0.005.
- **First bill check (2026-11-27,** [evidence](milestones/evidence/m4a-cost-check-2026-11-27.md)**):**
  - PostgreSQL B1MS and the Standard registry appear as **"Free" meters at €0**.
  - Container Apps has no meter at all: no management fee, usage within the free grant.
  - Storage and logs: €0.001.
  - **Month to date: €3.07**, all of it Azure OpenAI tokens from M2b/M3, matching the token-based estimate.
  - Data can lag a day: checked again before M4b goes live.

## Estimate for M4a (shared 2026-11-25, before anything is created)

> **Changed 2026-11-26, during creation:** the database, registry and apps run in **North Europe** (ADR-0021). Germany
> West Central refused PostgreSQL for this subscription, West Europe refused new customers, and Sweden Central had no
> B1ms capacity. North Europe list prices are slightly lower:
> - PostgreSQL B1ms $0.018/h, storage $0.1265/GB-month (≈ $17/month)
> - Standard registry $0.6666/day
> - Container Apps rates are the same
> - Log Analytics: first 5 GB a month free, then $2.76/GB
>
> The free amounts don't depend on the region. The estimate below is unchanged.

List prices, Germany West Central, from the Azure Retail Prices API (2026-11-25). Free amounts from the official
free-services and purchase-options pages.

| Resource | List price | Months 1–12 | After 12 months |
|---|---|---|---|
| PostgreSQL Flexible Server B1ms + 32 GB, **one** server for dev and prod | $0.0199/h + $0.137/GB-month ≈ $19/month | €0: 750 h/month B1MS, 32 GB storage, 32 GB backup free for new pay-as-you-go customers | ≈ $19/month |
| Container Registry **Standard** (one) | $0.6666/day ≈ $20/month | €0: one Standard registry free | switch to Basic ($0.1666/day ≈ $5) or GHCR (free once the repository is public) |
| Container Apps, consumption, every app at 0 replicas | vCPU $0.000024/s active, $0.000003/s idle; memory $0.000003/GiB-s | €0: free grant 180,000 vCPU-s, 360,000 GiB-s, 2M requests per month | €0 |
| Storage (blob + queues, LRS hot), KEDA queue polling | $0.0196/GB-month; queue operations $0.004 per 10K | < €0.50 | < €0.50 |
| Log Analytics, one workspace per environment, daily cap 0.08 GB | $2.99/GB after the free amount | €0 if within the free monthly amount (to confirm on the bill) | €0 |
| Azure OpenAI (dev account from M2b) | pay per token | ≈ $0.005 per document read | same |
| **Total** | | **≈ €0.50–2 a month** | **re-plan before the free year ends (≈ November 2027)** |

**Risks checked on the first bill:**
- The free tier must show the database and the registry at €0. If not, the fallback is to stop the server when
  not demoing (≈ €5 a month).
- Container Apps has a new meter, `Environment Management Hour` ($0.10/h, effective 2026-11-01). The billing docs say
  it applies to dedicated workload profiles, private endpoints and planned maintenance, none of which M4 uses.
  This is confirmed on the bill the day after creation.

## M3 measured (2026-11-25)

- **Created (free):**
  - Document Intelligence F0 (500 pages/month free)
  - a user-assigned managed identity with a federated credential
  - a GitHub environment and a private release asset
  - gpt-5.4-mini capacity raised 20 → 100 (a rate limit, not a cost)
- **Azure OpenAI live runs:** 6 recorded runs (4 × 79 dev documents, 2 × 127 test documents, the second from
  GitHub) = **$3.36**, plus a 9-document trial (about $0.05) → **about $3.41 (≈ €3.10)**. Calculated from reported tokens × list price, per run in
  `eval/recordings/`. Plan estimate: €3–6; cap per run $2; nothing exceeded.
- **Per document (held-out test):** $0.0054 at reasoning effort low; effort medium costs $0.0090 on dev.
- **Document Intelligence baseline:** €0 on F0 (would be $10 per 1,000 pages on S0).
- **To check:** the Azure cost view after 1–2 days confirms these estimates and that F0 stays free.

## M2b measured (2026-11-24)

- **Created:** resource group `rg-belegfluss-ai-dev` with one Azure OpenAI account (S0) and one gpt-5.4-mini Data Zone
  Standard deployment (capacity 20), Germany West Central. Pay per token; no base fee expected. **To check:** the
  Azure cost view after 1–2 days (it lags), to confirm that no fixed charge appears.
- **First live run:** 4 synthetic documents, 7,937 input + 2,158 output tokens → **$0.0172 in total, about $0.0043 per
  document** (calculated from reported tokens and the list price;
  [evidence](milestones/evidence/m2b-live-run-2026-11-24.md)). That is about 4× below the worst-case assumption.
- **New estimate for M2b:** ~150 live runs × $0.0043 ≈ **$0.65 (about €0.60)**; the €10 budget alert stays on.

## Estimate for M2b (shared 2026-11-24, before anything is created)

> **Changed 2026-11-24, before creation:** the subscription has **0** Data Zone Standard quota for gpt-5-mini in
> Germany West Central and six other EU regions (`az cognitiveservices usage list`), but 200 for **gpt-5.4-mini
> (2026-03-17)**. With the owner's agreement the deployment uses gpt-5.4-mini: $0.825 input / $4.95 output per 1M
> tokens (Data Zone, Retail Prices API 2026-11-24). Same assumption as below → about **$0.019 per document**. Live
> runs are capped at about 150 in M2b → **about €2.50 worst case**; the first 4 measured calls replace the
> assumption. The original estimate stays below for the record.

- **Resource:** Azure OpenAI with a pay-per-token **Data Zone Standard (EU)** deployment of **gpt-5-mini
  (2025-08-07)** in Germany West Central. Available there per the
  [region table](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
  (updated 2026-10-19).
- **Price** ([Azure Retail Prices API](https://prices.azure.com/api/retail/prices), 2026-11-24, per 1M tokens):
  gpt-5-mini Data Zone $0.275 input / $2.20 output; for comparison gpt-4.1-mini $0.44 / $1.76 and gpt-5.4-mini
  $0.825 / $4.95.
- **Assumption:** ~5,000 input tokens (page images, text layer, schema) and up to ~3,000 output tokens (including
  reasoning) per document → about $0.008 per document. Development: 300–500 live runs → **about €2–4 in total**.
  CI makes no paid calls. The real token usage of the first calls is measured and replaces this assumption.
- **To verify when creating:** that the pay-per-token deployment has no monthly base fee.

## Notes for M4 (written in M0; superseded by the M4a estimate above)

Prices did not render on the Azure pricing pages during M0, so all of these are **open**:
- Container Apps: consumption plan; monthly free grant of 180,000 vCPU-s, 360,000 GiB-s and 2M requests
  ([pricing](https://azure.microsoft.com/en-us/pricing/details/container-apps/)). The validator needs memory, so
  check whether it fits.
- PostgreSQL Flexible Server Burstable B1ms (smallest; "not recommended for production")
  ([compute](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/concepts-compute-storage)).
- Storage (blob + queue), Key Vault, container registry, Log Analytics ingestion, Azure OpenAI tokens.
- Budget alert from the first deployment.
