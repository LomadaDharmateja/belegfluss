# Invoklar (formerly Belegfluss) — Plan

> Living roadmap. Updated at the end of every session. Changes to the plan are explained in an ADR and logged in
> [docs/PROJECT_LOG.md](docs/PROJECT_LOG.md). Last update: **2026-12-14 (M10 done: live at app.invoklar.de with email in and out; GIFs, README, write-up, claims audit)**.

## Status

| # | Milestone | Key output | Status |
|---|---|---|---|
| M0 | Research & design | Verified research, interview guide, architecture, ADRs 0001–0009, this plan | ✅ done (PR #1, approved 2026-11-23) |
| M1 | Local foundation | Monorepo, FastAPI + Postgres + Next.js (DE/EN), auth, upload, Docker Compose, CI | ✅ done (PR #2, approved 2026-11-24, [M1.md](docs/milestones/M1.md)); interviews deferred, see §4 |
| M2a | Reading & validating (deterministic) | XML/ZUGFeRD reading, official validator, worker, business checks, document page | ✅ done (PR #7, approved 2026-11-24, [M2a.md](docs/milestones/M2a.md)) |
| M2b | LLM extraction, review, export | Azure OpenAI (EU Data Zone) for plain PDFs/photos, review step, ZIP + CSV export | ✅ done ([PR #9](https://github.com/LomadaDharmateja/belegfluss/pull/9), approved 2026-11-25, [M2b.md](docs/milestones/M2b.md)). Model changed to gpt-5.4-mini (no EU quota for gpt-5-mini) |
| M3 | Evaluation & quality gates | Labelled set, field-level accuracy report, CI gate | ✅ done ([PR #11](https://github.com/LomadaDharmateja/belegfluss/pull/11), approved 2026-11-25, [M3.md](docs/milestones/M3.md)): test 71.7 % document accuracy, gate blocks regressions (PR #10) |
| M4 | Azure with Terraform | Container Apps, Postgres, Blob/Queue, Managed Identity, Entra, Azure OpenAI, CI/CD, budget alert | ✅ done: M4a ([PR #13](https://github.com/LomadaDharmateja/belegfluss/pull/13), [M4a.md](docs/milestones/M4a.md)) dev; M4b ([M4b.md](docs/milestones/M4b.md)) repository public, budget alerts tested, **prod live since 2026-12-03** behind the owner's approval, after a 4-day quota wait ([incident](docs/incidents/2026-11-29-prod-release-blocked-by-quota.md)) |
| M5 | First real users | Split (2026-12-02): **M5a** operations (App Insights, alerts, dashboard, runbooks, incidents) · **M5b** ready for users (export, delete, legal pages, consent) · **M5c** pilot | 🟡 M5a ✅ done (alert drill: email address verified, test alert arrived). **M5b ✅ done** (2026-12-04, [PR #25](https://github.com/LomadaDharmateja/belegfluss/pull/25), [#26](https://github.com/LomadaDharmateja/belegfluss/pull/26), [ADR-0027](docs/decisions/0027-data-rights-and-legal-pages-for-the-pilot.md), [M5b](docs/milestones/M5b.md)): export, account deletion, terms gate with AVV, legal pages; verified on dev with a second account, live on prod, linked in the README ([ADR-0025](docs/decisions/0025-telemetry-opentelemetry-keyless-no-key-vault-yet.md), [ADR-0026](docs/decisions/0026-terraform-rewrites-worker-queue-rule.md)). **M5c** ([ADR-0028](docs/decisions/0028-pilot-onboarding-and-measurement.md), [pilot kit](docs/pilot/README.md)): tooling live on prod (delete a document, sample invoices, a read-only pilot report; [baseline report](docs/pilot/reports/2026-12-04-baseline.md): 0 pilot users); **⏸ paused (owner, 2026-12-07, [ADR-0029](docs/decisions/0029-build-before-recruiting-pilot-paused.md)):** no network to recruit from; finish M6–M9 first, recruit with public posts at M10. **▶ Recruiting since 2026-12-15** (two LinkedIn posts); [report 2026-12-26](docs/pilot/reports/2026-12-26.md): 0 sign-ups. Prod stays live and open |
| M6 | Automation | Split (2026-12-07): **M6a** email in (forwarding address, n8n, Key Vault) · **M6b** email out (reminders, monthly accountant export) | ✅ **done on dev** (2026-12-07). **M6a** ([PR #30](https://github.com/LomadaDharmateja/belegfluss/pull/30), [#31](https://github.com/LomadaDharmateja/belegfluss/pull/31), [#32](https://github.com/LomadaDharmateja/belegfluss/pull/32), [M6a](docs/milestones/M6a.md)): verified with simulated emails; prod has the Key Vault, and n8n is off until the domain is bound in M10 (owner: buys it now, binds later). **M6b** ([PR #38](https://github.com/LomadaDharmateja/belegfluss/pull/38), fixes [#39](https://github.com/LomadaDharmateja/belegfluss/pull/39)–[#41](https://github.com/LomadaDharmateja/belegfluss/pull/41), [M6b](docs/milestones/M6b.md)): checked on dev with real emails; prod has the email resources, and sending waits for the custom domain (M10) |
| M7 | Fine-tuning & serving | LoRA fine-tune of a small open model, vLLM serving, comparison vs Azure OpenAI | ✅ done (2026-12-10, [PR #43](https://github.com/LomadaDharmateja/belegfluss/pull/43) and the part 2 PR, [M7.md](docs/milestones/M7.md)): Qwen3-VL-2B + LoRA on Kaggle, public on Hugging Face; 85.0 % vs 71.7 % on known layouts, 89.4 % each on new ones, 4.5× slower; **not in prod** ([ADR-0035](docs/decisions/0035-open-model-not-in-prod.md)). Compared on Kaggle: no Azure GPU quota ([ADR-0034](docs/decisions/0034-comparison-on-kaggle-no-azure-gpu-quota.md)) |
| M8 | Kubernetes | AKS + Helm, KEDA, rollout strategy, autoscaling, keep-or-tear-down decision | ✅ done (2026-12-11, PRs [#45](https://github.com/LomadaDharmateja/belegfluss/pull/45)–[#51](https://github.com/LomadaDharmateja/belegfluss/pull/51) and the final PR, [M8.md](docs/milestones/M8.md)): a rehearsal next to dev in Sweden Central (North Europe allowed no VM size); 0 failed of 9,602 requests in a rolling release, a 90/10 canary, HPA plus a second node under load, KEDA 0 → 3 in 13 s, a rebuild in about 12 minutes; about €0.93 of the €6 cap (actual); **torn down** ([ADR-0037](docs/decisions/0037-aks-torn-down-container-apps-stay.md)) |
| M9 | Hardening | Security review, GDPR features complete, EU AI Act assessment, load test, restore test | ✅ done (2026-12-11), split: **M9a** security ✅ ([PR #53](https://github.com/LomadaDharmateja/belegfluss/pull/53), [M9a.md](docs/milestones/M9a.md)): row-level security failing closed ([ADR-0038](docs/decisions/0038-row-level-security-fail-closed.md)), every route tested from the schema, ZAP weekly, [ASVS 5.0 L1](docs/security/asvs-l1.md) 43 pass / 5 fixed / 3 accepted / 19 n/a, networking risks accepted ([ADR-0039](docs/decisions/0039-network-exposure-accepted-until-paying-users.md)) · **M9b** ✅ ([PR #58](https://github.com/LomadaDharmateja/belegfluss/pull/58), [M9b.md](docs/milestones/M9b.md)): retention per organisation (off by default), activity view, [EU AI Act assessment](docs/legal/eu-ai-act.md), restore drill (database in 8.1 min, counts equal), load test (API meets its target; web only when warm, readiness check added) |
| M10 | Launch & write-up | Split (2026-12-12): **M10a** rename to Invoklar, AI help page, dependencies · **M10b** the domain `invoklar.de`, email in and out on prod · **M10c** GIFs, README, write-up, final claims audit | ✅ done (2026-12-14, [M10.md](docs/milestones/M10.md); [ADR-0040](docs/decisions/0040-renamed-to-invoklar-before-launch.md): renamed, because another company uses "Belegfluss" in the same field). **M10a ✅** on prod; **M10b ✅** live on prod since 2026-12-14 (`app.invoklar.de`, emails in and out, checked with real emails; fix [PR #68](https://github.com/LomadaDharmateja/belegfluss/pull/68)); **M10c ✅** GIFs from prod, README, [write-up](docs/launch/write-up.md), [demo script](docs/launch/demo-script.md), claims audit. The pilot (M5c) continues |

**Order confirmed (2026-11-23):** Azure deployment (M4) comes only after the full workflow is built and evaluated
(M1–M3). See [§4](#4-proposed-changes-to-the-roadmap) for the review outcome of proposals P1–P3.

## 1. Definition of done (every milestone)

A milestone is done when **all** of these hold:
1. **Tests:** all tests pass locally and in CI (command + output shown in the PR). New features have tests, and bugs
   have a regression test first.
2. **Docs:**
   - `docs/milestones/M<n>.md` written (Like I'm 10 / Technical / For interviews)
   - ADRs for significant decisions
   - `ARCHITECTURE.md`, `README.md` and this plan updated
   - `docs/PROJECT_LOG.md` entry added
3. **Claims audit:** every claim in README/docs marked confirmed / caveat / unverified. Unverified claims are fixed
   or removed.
4. **Clean-up pass:** dead code deleted, names and structure simplified.
5. **Security & privacy:** no secrets in git (secret scan green), no invoice content in logs, new data flows listed
   in ARCHITECTURE §7.
6. **Cost:** free tiers first. Paid services are used where they clearly add value (e.g. Azure OpenAI for
   extraction, or a larger model where accuracy needs it). Every paid resource is estimated in
   [docs/COSTS.md](docs/COSTS.md) and the estimate is shared **before** the resource is created.
7. **Git:** milestone branch `m<n>-<topic>`, small Conventional Commits, one PR with a summary, merged after review.

## 2. Milestones in detail

### M0 — Research & design (no application code)
- **Tasks:** verify rules/formats/validator/test data/export with official sources; validator smoke test; interview
  guide; architecture; ADRs; this plan; doc skeleton; private GitHub repo + PR.
- **Acceptance:** every fact in `docs/research/einvoicing.md` has a source link and status; the validator smoke test
  is reproducible from the evidence log; diagrams render; PR open.

### M1 — Local foundation
- **Tasks:**
  1. Repo layout per [ADR-0002](docs/decisions/0002-plain-monorepo-layout.md); `uv` (Python 3.12+) and `pnpm`
     workspaces; pre-commit (ruff, mypy, eslint, prettier, gitleaks).
  2. **API:** FastAPI app with `/health`, `/me`, organisations + memberships, `POST /documents` (multipart upload,
     size/type limits, SHA-256, original to Blob), `GET /documents`. PostgreSQL + SQLAlchemy 2 + Alembic. Audit
     event on upload. Data-access layer that requires `org_id`.
  3. **Auth:** Entra External ID dev tenant (country Germany, data location recorded, ADR-0003 condition). MSAL React
     in web; JWT validation in API; locally signed test tokens in tests.
  4. **Web:** Next.js (App Router) + TypeScript strict. DE/EN via an i18n library (M1 ADR). Pages: sign-in, inbox
     (upload + list), settings (language). Typed API client generated from OpenAPI, with a CI check that fails if it
     is out of date.
  5. **Docker Compose:** web, api, postgres, azurite. `.env.example` documents every variable.
  6. **CI (GitHub Actions):** lint + type check + tests for Python and TypeScript, build images, secret scan, path
     filters.
  7. **Interviews:** run at least 3 of the 5 interviews in parallel (they decide the M2 priorities).
     → **Deferred** on 2026-11-24 (see §4, P2).
- **Acceptance criteria:**
  - `docker compose up` → sign in → upload an official test XML and a PDF → both listed as `received`, in German and
    English.
  - Test proves that user A cannot list or fetch organisation B's documents.
  - Upload limits are enforced (oversized/unsupported file → clear error, in both languages).
  - CI is green on the PR, and the secret scan is green.

### M2 — Reading & validating invoices

**Split into two PRs (decided 2026-11-24):** M2a = tasks 1–7, 9 and the invoice view and findings list of task 10
(no cloud service, €0). M2b = tasks 8, 10 (review, corrections, approve) and 11, with its own plan and cost
estimate before it starts. Status: M2a done ([M2a.md](docs/milestones/M2a.md)); the FeRD Schematron spike (task 4)
was not done and stays optional. M2b built ([M2b.md](docs/milestones/M2b.md)): task 8 with **gpt-5.4-mini** instead
of gpt-5-mini ([ADR-0016](docs/decisions/0016-ai-extraction-azure-openai-verified-by-code.md)), tasks 10 and 11 per
[ADR-0017](docs/decisions/0017-review-approval-and-export.md). All five acceptance criteria are met (evidence in M2b.md).

- **Tasks:**
  1. `scripts/fetch-test-data` (pinned + SHA-256, [ADR-0008](docs/decisions/0008-test-data-sourcing-and-licensing.md)).
  2. Classifier: UBL / CII / PDF with embedded XML / unstructured.
  3. Parsers → one invoice model (EN 16931 BTs). **Spike:** official KoSIT visualisation step-1 transform (via Saxon)
     vs. own `lxml` mapping, then an ADR.
  4. ZUGFeRD: extract embedded XML; detect profile; flag MINIMUM/BASIC-WL as "not an e-invoice" (F3). **Spike:** FeRD
     Schematron as an extra KoSIT scenario.
  5. Validator container + Python client + finding mapping ([ADR-0005](docs/decisions/0005-validator-as-internal-daemon.md)).
     Measure memory and set `-Xmx`.
  6. Worker, queue, sweeper, poison queue ([ADR-0004](docs/decisions/0004-jobs-storage-queue-with-db-status.md)).
  7. Business checks:
     - VAT maths per rate
     - exact and semantic duplicates
     - mandatory fields (KoSIT/FeRD Pflichtangaben table, F29)
     - PDF-vs-XML consistency (F15)
     - small-amount rules (F11)
     - plausible VAT rates
     - foreign currency
  8. LLM extraction for unstructured PDFs/images (Azure OpenAI EU Data Zone, structured output) with
     verification-based confidence ([ADR-0006](docs/decisions/0006-deterministic-first-llm-boundary.md)). Local dev
     uses `az login` credentials, so no API keys.
  9. Curated DE/EN explanations for the most frequent rule codes.
  10. UI:
      - invoice view (sandboxed rendering)
      - findings list
      - review step ("needs your check") with field corrections, audited
      - approve
  11. Basic export: ZIP of originals + CSV ([ADR-0009](docs/decisions/0009-accountant-export-zip-and-csv-first.md)).
- **Acceptance criteria:**
  - All 86 official test-suite files are classified and parsed without error.
  - For every official case, parsed totals (BT-106, BT-109, BT-110, BT-112, BT-115) equal the XML values exactly.
  - Validator results for the official standard cases are "acceptable". Deliberately broken variants are rejected
    with the expected rule codes (regression tests).
  - A synthetic plain-PDF invoice goes end to end through LLM extraction, and a deliberately wrong field is caught
    by verification and routed to review.
  - Exported originals are byte-identical to the uploads (hash test). The CSV opens correctly with umlauts.

### M3 — Evaluation & quality gates
- **Tasks:**
  - Labelled set:
    - official XML rendered to PDF (exact labels)
    - synthetic layouts
    - photo/scan variants
    - split into dev and **held-out test** sets
  - Field-level metrics: exact match after normalisation; amounts exact to the cent; per-field and per-document
    accuracy; verification catch-rate; cost and latency per document.
  - Eval runner + Markdown/HTML report in `eval/reports/`, baseline committed.
  - CI gate:
    - deterministic (XML) suite must stay at 100%
    - LLM eval runs on recorded responses for PRs, and live runs on demand/nightly with a cost cap
    - a PR that lowers accuracy below the baseline fails
  - Optional baseline: Document Intelligence `prebuilt-invoice`.
- **Status (2026-11-25):** done, PR #11 approved ([M3.md](docs/milestones/M3.md)). Dataset 206 documents (86 official renders, 80
  synthetic, 40 photo/scan variants); dev work found two product bugs (receipts, amount due); held-out test 71.7 %;
  DI F0 compared; gate in CI, demo regression PR #10 blocked; live runs from GitHub via OIDC (first run 2026-11-25 after fixing the subject format: 74.8 %, 12 of 127 documents
  changed result between two identical runs).
- **Acceptance criteria:**
  - A report with numbers, dataset version and model/prompt version is committed.
  - A deliberate regression PR is shown to be blocked by the gate.

### M4 — Azure with Terraform
- **Tasks:**
  - Terraform (azurerm) with remote state in Azure Storage. Modules for:
    - resource group
    - Container Apps environment + apps
    - PostgreSQL Flexible Server
    - Storage (blob + queue)
    - container registry
    - Log Analytics (Key Vault and Application Insights moved to M5, ADR-0021: no secret exists to store yet)
    - Azure OpenAI deployment
    - Managed Identities + role assignments
    - **budget alert**
  - Environments `dev` and `prod`. Region as built: North Europe for apps and data (ADR-0021: Germany West
    Central refused PostgreSQL for this subscription); AI and identities stay in Germany West Central.
  - GitHub Actions with OIDC federation (no cloud secrets in GitHub): test → build → scan → push → deploy dev → smoke
    test → manual approval → prod.
  - Split (agreed 2026-11-25): **M4a** Terraform foundation, dev, release pipeline to dev; **M4b** prod, manual
    approval, budget alert test, repository goes public.
  - Budget (agreed 2026-11-25): about €0.50–2 a month in year one. One free-tier database server for dev and prod;
    everything scales to zero. Custom domain moved to M5 (default HTTPS addresses until then).
  - Cost estimate in COSTS.md **before** the first `apply`.
  - Before the repo goes public: choose a licence, re-check that no personal data or secrets are in the git
    history, and add THIRD_PARTY notices. Run logs become public too: `azure/login` prints the client,
    tenant and subscription IDs (identifiers, not secrets): delete old runs or mask them.
- **Acceptance criteria:**
  - The app is live at a public URL.
  - `terraform plan` shows no drift.
  - The budget alert is tested.
  - Managed Identity is used for DB/Blob/Queue/OpenAI (no keys in config).
  - Measured monthly cost is recorded.

### M5 — First real users

**Split into three PRs (decided with the owner, 2026-12-02):**
- **M5a, operations** (first; needs nothing personal from the owner):
  - telemetry to Application Insights, keyless (ADR-0025)
  - 4 metric alerts to the owner's email, a workbook dashboard, an uptime probe every 6 hours
  - runbooks and `docs/incidents/`
  - Key Vault waits for the first real secret (ADR-0025 supersedes that point of ADR-0021)
- **M5b, ready for real users** ✅ done 2026-12-04 ([M5b](docs/milestones/M5b.md)):
  - "export my data" and "delete my organisation" (built as "delete my account", ADR-0027)
  - Impressum, privacy policy, consent; browser telemetry is decided here, together with consent
  - AVV template, processing records, a feedback channel, the BMF re-check
  - The Impressum needs the owner's name and a postal address that becomes public, so the owner decides that first.
  - Follow-ups: delete a single document, and `/me` on every poll, both done in M5c (ADR-0028).
- **M5c, pilot** (needs prod live; ADR-0028, [docs/pilot/](docs/pilot/README.md)):
  - ~~interviews and~~ onboarding of at least 3 users. **The owner chose onboarding without interviews**
    (2026-12-04); a 2-week follow-up and the week-2 return are the substitutes
  - usage metrics, and reports from the dashboards: `scripts/azure/pilot-report.ps1` (read-only, aggregates, samples
    and the owner left out), two workbook panels, uptime from request success plus the probe
  - built first (2026-12-04): delete a single document, "try with sample invoices", `/me` asked once per page
  - the domain stays the Azure address (owner, 2026-12-04)

- **Tasks:**
  - Before the first real user:
    - Impressum (§ 5 DDG)
    - privacy policy (Datenschutzerklärung)
    - consent flow
    - data-processing agreement (AVV) template
    - processing records
    - "export my data" and "delete my organisation" working
  - Pilot onboarding of 3–10 users from the interviews.
  - Application Insights with OpenTelemetry (privacy allowlist), keyless (M5a, ADR-0025; Key Vault waits for the first
    real secret, expected in M6). Dashboards; alerts (error rate, failed dependencies such as the validator, error
    logs, budget).
  - Custom domain with a managed certificate (moved from M4), if needed for the pilot. Decide whether `web` keeps one
    replica for certificate renewal (≈ €4 a month).
  - `docs/incidents/` with a post-mortem template.
  - Privacy-friendly usage metrics (no tracking cookies without consent).
  - A feedback channel.
  - Re-check the BMF FAQ/letters for changes.
- **Acceptance criteria:**
  - ≥ 3 real users have processed real invoices with consent.
  - Uptime, usage numbers and incidents are reported **from dashboards and logs** (screenshots/exports as evidence).
    No invented numbers.

### M6 — Automation (n8n)
Split on 2026-12-07 into **M6a, email in** and **M6b, email out**.

- **M6a, email in** (ADR-0030, ADR-0031): built 2026-12-07.
  - **Licence ADR:** n8n is used "behind the scenes" (licence FAQ checked); before any charging, ask
    license@n8n.io.
  - **A per-organisation inbound address:** secret, hashed, rotatable, opt-in. Ingestion is idempotent (Message-ID
    hash plus SHA-256), at most 10 attachments, inline images skipped, small images rejected, daily caps.
  - **n8n headless:** the workflows are baked into the image from git, the app scales to zero, and it has its own
    identity.
  - **Key Vault** holds the two keys. The API checks the Mailgun signature and binds each token to one email
    against replay.
  - **Tests:** the workflow is tested end to end in CI with simulated Mailgun posts (`automation.yml`).
  - **Released 2026-12-07.**
    - **Dev:** checked with simulated emails, and n8n is switched on.
      - A new invoice was stored and checked, with "· by email".
      - The resend was counted as "already there".
      - Forged or unknown posts got 406, for the right reason in the API.
      - Nothing identifying in the logs.
      - Cold start 89.8 s. A cut-off first delivery is stored by the retry (ADR-0030, update).
    - **Prod:** the Key Vault is there, and n8n is off.
  - **Done:** [M6a.md](docs/milestones/M6a.md) with the claims audit.
    - **Also fixed:** n8n kept each email for up to an hour despite "save no run data" (soft delete); now erased
      within a minute, with a test.
  - **Moved to M10 (owner, 2026-12-07):** binding the domain, the real forward on prod, and Mailgun's real timeout
    and size limit. The owner buys the domain now.
- **M6b, email out** (ADR-0032): built and checked on dev 2026-12-07.
  - **Owner decisions:** the API sends with Azure Communication Services, keyless (not n8n); the accountant gets a
    monthly link (14 days).
  - **Built:** double opt-in for every address, with caps; a daily "needs your check" note from 07:00 Berlin; last
    month's link from the 1st; public pages that take the token from the URL fragment; stop links; the privacy
    policy section.
  - **Dev check with the owner's mailbox:** every step passed after three fixes (#39 the link pages lost their
    token, #40 a flaky release gate, #41 the stop page's wording). Every email landed in spam with Azure's managed
    sender.
  - **Prod:** the resources exist, and sending is off until the custom domain is bound (M10).
  - **Done:** [M6b.md](docs/milestones/M6b.md) with the claims audit.
  - **Not built:** DATEV (only if accountants ask), a quarterly option, escalating reminders.
- **Acceptance criteria:**
  - A forwarded email with an XRechnung attachment appears processed in the inbox.
  - Duplicate forwards don't create duplicates.
  - Workflows are exported and versioned in git.

### M7 — Fine-tuning & serving
- **Tasks:**
  - Choose a small open vision-language model (licence check).
  - LoRA fine-tune on the M3 dev set + synthetic data (never the held-out test set, never user data without consent).
  - Serve with vLLM (OpenAI-compatible endpoint, so the same extractor interface).
  - Compare accuracy, latency and cost per document vs Azure OpenAI on the held-out set.
  - ADR: use in prod or not.
  - **GPU cost estimate shared first** (paid GPU time is acceptable where it adds value).
- **Acceptance criteria:** comparison report with reproducible configs, and a cost table.
- **Status: ✅ done (2026-12-10).**
  - ✅ Model chosen by the spike: Qwen3-VL-2B-Instruct (apache-2.0)
    ([ADR-0033](docs/decisions/0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md)).
  - ✅ LoRA fine-tune on Kaggle (free), public on Hugging Face at a pinned revision.
  - ✅ Validated with vLLM on a T4: 15.0 % → 80.0 % on the same 60 documents, 91.0 % on all 178
    ([report](eval/reports/m7/validate.md)).
  - **Changed:** Azure gave the subscription no serverless T4 quota, and the request couldn't be filed. So the
    comparison ran on Kaggle's T4, with the same vLLM and arguments, and Azure costs are calculated
    ([ADR-0034](docs/decisions/0034-comparison-on-kaggle-no-azure-gpu-quota.md)). `gpu.tf` stays, off.
  - ✅ Comparison ([report](eval/reports/m7-comparison.md)):
    - **Test split:** 85.0 % against 71.7 % for `gpt-5.4-mini` (p = 0.0005).
    - **New layouts:** 89.4 % each, but the checks caught 0 of its 5 mistakes against 4 of 5.
    - **Speed:** 4.5× slower.
    - **Cost:** more per document at every volume, with a cost table for 100 to 10,000 documents a month.
  - ✅ Decision: not in prod ([ADR-0035](docs/decisions/0035-open-model-not-in-prod.md)).
    [M7.md](docs/milestones/M7.md) with the claims audit.
  - **Azure cost:** about €0.19.

### M8 — Kubernetes
- **Tasks:**
  - AKS (free control-plane tier, small node pool) with Terraform.
  - Helm charts per component.
  - KEDA for the worker, HPA for api/web.
  - Workload Identity.
  - NetworkPolicy (only the worker reaches the validator).
  - Rolling and canary strategy.
  - Migration runbook.
  - **Time box + cost cap** agreed first; keep-or-tear-down ADR at the end
    ([ADR-0007](docs/decisions/0007-container-apps-first-aks-later.md)).
- **Acceptance criteria:**
  - The same smoke tests pass on AKS.
  - A zero-downtime rollout is demonstrated.
  - Autoscaling is demonstrated under load.
  - Costs are recorded.

- **Status: ✅ done (2026-12-11).**
  - **Owner's decisions:** 20 cluster-hours and €6, Azure's free name (no domain yet), no local helm, no AKS
    sign-in address.
  - **Design:** [ADR-0036](docs/decisions/0036-aks-rehearsal-next-to-dev.md). **Teardown:**
    [ADR-0037](docs/decisions/0037-aks-torn-down-container-apps-stay.md).
  - **Measured** ([M8.md](docs/milestones/M8.md), [evidence](docs/milestones/m8/)):
    - all smoke tests passed
    - rolling release: 0 failed of 9,602
    - canary: 360 / 40
    - HPA plus a second node under load: 0 failed of 154,198
    - KEDA: 0 → 3 in 13 s, back to 0 after 5 minutes
    - rebuild from nothing: about 12 minutes
  - **Cost:** about 4.1 cluster-hours, €0.93 actual ([COSTS](docs/COSTS.md)). Everything is destroyed, and the code
    stays for a rebuild.
  - **Carried to M9:** the validator is reachable from anything inside the Container Apps environment (only AKS
    gave per-app isolation).

### M9 — Hardening
- **Tasks:**
  - Security review (OWASP ASVS Level 1 checklist), DAST baseline scan, dependency/image scanning, SBOM.
  - Tenant-isolation tests; PostgreSQL row-level security as defence in depth.
  - GDPR features complete (retention settings, audit-log viewer).
  - EU AI Act assessment (role, risk class, transparency duties) as a written document.
  - Load test (k6) with stated targets.
  - Backup/restore drill.
- **Acceptance criteria:** written reports with evidence; findings fixed or accepted with reasons.
- **Status (2026-12-11):**
  - **Owner's decisions:** build RLS; retention off by default (3, 6, 12 or 24 months); accept the two networking
    risks (€0).
  - ✅ **M9a:**
    - row-level security, with the whole suite running as the owner (372 tests)
    - a route-isolation test over the schema
    - the ZAP workflow
    - the ASVS checklist
    - fixes: XML parser, headers, docs off in Azure, web CSP, dependency policy and backlog
  - ✅ **M9b** ([M9b.md](docs/milestones/M9b.md)):
    - retention (off by default) and the activity view, with the privacy policy updated
    - the EU AI Act assessment (provider, not high-risk, AI literacy)
    - the restore drill (8.1 min, counts equal; a file back in 2.9 s)
    - the load test (targets met when warm; the web readiness check added after a miss)
  - **For M10:** the AI-literacy help text, and the open Dependabot PRs (#54 to #57).

### M10 — Launch & write-up
- **Tasks:** final README with screenshots and results linked to evidence; demo; final claims audit; public write-up
  of the journey (including plan changes).
- **Re-planned 2026-12-12** (owner's decisions, [ADR-0040](docs/decisions/0040-renamed-to-invoklar-before-launch.md)):
  - **The name check found a conflict:** another company prepares a product called "Belegfluss" for tax firms.
    There's no registered mark, but the field is the same. **Renamed to Invoklar** before anyone outside sees it.
  - **Full launch:** the domain `invoklar.de`, invoices by email and emails out on prod, then posts that also
    recruit pilot users.
  - **Cold start stays:** prod scales to zero (€0). A first visit after a quiet period took 30.5 s. The web now
    wakes the API when it starts, so the two cold starts overlap.
  - **Demo:** GIFs in the README; the owner records a narrated video from a script.
- **Split:**
  - **M10a** (rename, help page, dependencies):
    - the rename, tested so the old name can't creep back
    - the AI-literacy page `/hilfe` (EU AI Act Art. 4)
    - the API wake-up
    - Dependabot #54–#57
  - **M10b** (the domain, about 30–45 minutes of the owner's clicks):
    1. the owner buys `invoklar.de`
    2. `app.invoklar.de` with a free managed certificate, and the sign-in redirect
    3. Mailgun EU on `in.invoklar.de` ([runbook §3](docs/runbooks/inbound-email.md)), `AUTOMATION_ENABLED` for prod
    4. Azure Communication Services on `mail.invoklar.de` ([runbook §3](docs/runbooks/email-out.md)),
       `EMAIL_OUT_ENABLED` for prod
    5. real checks with the owner's addresses
    - **✅ Done 2026-12-14, all five steps live on prod.** The web address, the sign-in and emails out passed:
      emails land in the inbox. The first real forward found a bug, Gmail attachments being dropped; it was fixed in
      [PR #68](https://github.com/LomadaDharmateja/belegfluss/pull/68). After its release, a forwarded XRechnung
      arrived and was checked, and the same file again counted as "already there".
  - **M10c** (launch material):
    - GIFs from prod, the README rewritten
    - `docs/launch/write-up.md`, the demo script
    - post drafts and CV bullets, kept out of git
    - the final claims audit in M10.md, the branch clean-up
    - **✅ Done 2026-12-14:** three GIFs recorded on prod with test data, the README rewritten around the live
      link, the write-up finished (with the Gmail bug), the demo script in English and German, the drafts in the
      git-ignored `launch-private/`, 28 claims audited (3 with a caveat, 2 removed), 3 merged branches deleted. The
      activity-label fix ships with this PR.
- **Acceptance criteria:**
  - every number in the public material points to evidence in the repo
  - the pilot (M5c) continues after M10 with the weekly report: its acceptance needs 3 organisations for 4 weeks

## 3. Risks

Likelihood/impact: L = low, M = medium, H = high.

| ID | Risk | L | I | Mitigation | When |
|---|---|---|---|---|---|
| **U1** | Not enough pilot users | M | H | Interviews deferred (2026-11-24): recruit and interview pilot users before M5 onboarding; accountants as a channel (one accountant → many clients); free pilot. **2026-12-04:** the owner recruits 3–5 from their network with the pilot kit, without interviews (ADR-0028). **2026-12-07:** no network to recruit from; recruiting moves to M10 with public posts (ADR-0029) | M10 |
| **U2** | Problem not painful enough: free ELSTER viewer, DATEV Unternehmen online, lexoffice/sevDesk already cover it (F17, F49) | M | H | Interviews with explicit kill/pivot criteria, **deferred to before M5** (risk stays open until then); position on the workflow (mixed inbox, checks, handoff) and the bilingual niche, not on "viewing XML". **2026-12-04:** interviews skipped by the owner (ADR-0028); the substitute signals are week-2 return in the pilot report and a 2-week follow-up ([pilot feedback](docs/research/pilot-feedback.md)). Still open, and open for longer: users come only at M10 (ADR-0029) | M10 |
| U3 | Users won't upload financial documents to an unknown tool | M | H | EU hosting, transparent architecture, Impressum + privacy policy, start with people who know us, open-source repo (from M4) | M5 |
| U4 | Few e-invoices before 2027/2028 | M | M | Value from day one through PDF extraction and checks. Volume grows sharply in 2027 (F9), so the timing works for us | M2 |
| **T1** | LLM extraction accuracy too low on photos/scans | M | M | Verification-based confidence + human review; eval gate; start with PDFs; photos as beta | M2–M3 |
| T2 | Format changes: XRechnung 4.0 (spring 2027), ZUGFeRD releases | H | M | Pinned versions; validator configs side by side; version stored with every result; watch releases | ongoing |
| T3 | ZUGFeRD validation gap (profile Schematron, PDF/A-3) | M | M | M2 spike; Mustang CLI as fallback | M2 |
| T4 | Validator memory / cold start in Container Apps | M | L | Measure, set `-Xmx`, min 1 replica in prod if needed | M2/M4 |
| T5 | Entra External ID + Next.js integration takes longer than planned | M | M | Spike first in M1; fallback per ADR-0003 | M1 |
| T6 | Malicious files (XXE, zip/PDF bombs, script injection in rendered HTML) | M | H | Hardened XML parser, size/page limits, sandboxed rendering, security tests | M1–M2, M9 |
| T7 | Scope: 11 milestones for one developer | H | M | Time box per milestone; P1 reorder; cut scope inside a milestone, never quality gates | ongoing |
| **L1** | Findings understood as tax advice / liability | M | H | Wording "please check", never "invalid / no input VAT" (F16); disclaimer; no verdicts | M2, M5 |
| L2 | GDPR duties before real users (privacy policy, AVV, TOMs, Impressum) | H | H | M5 checklist; public templates and guidance; no real data before it is done | M5 |
| L3 | Deletion vs. users' 8-year retention duty | M | M | Clear UX: export before delete; "Belegfluss is not your archive" (F18, F19) | M2, M9 |
| L4 | Licences: FeRD samples, EUPL examples, n8n Sustainable Use License | M | M | ADR-0008; n8n ADR in M6 | M2, M6 |
| L5 | Rules change (new BMF letters every October so far; reporting system planned, F21–F22) | H | M | Research doc dated; re-check BMF FAQ before M5 and after each October | ongoing |
| L6 | EU AI Act obligations | L | M | Written assessment in M9; transparency labels for AI-extracted fields from M2 | M2, M9 |
| L7 | The name: `belegfluss.de`, `.eu` and `.app` are registered by someone else (no site loads, checked 2026-12-07) | M | M | Check the DPMA trademark register before the public posts; rename if needed (ADR-0029). **Closed (2026-12-12):** no mark, but another company uses the name for a product in the same field; renamed to Invoklar, checked for domains, marks and web use ([ADR-0040](docs/decisions/0040-renamed-to-invoklar-before-launch.md)) | ✅ closed |
| **C1** | Azure costs creep (always-on DB, registry, log ingestion, AKS nodes, GPUs) | M | M | Budget alerts from first deploy; scale-to-zero; estimates in COSTS.md shared before creating; free tiers first | M4+ |
| C2 | LLM costs in CI evals | M | L | Recorded responses replayed on PRs (free); live eval on demand only, cost cap per run (M3: about $3.41 in total) | M3 ✅ |
| C3 | GPU cost for M7 | H | M | Short rented sessions or spot capacity; estimate shared first; small model | M7 |

## 4. Proposed changes to the roadmap

Review outcome (2026-11-23): **P1 declined**, **P2 and P3 adopted**. Logged in
[PROJECT_LOG](docs/PROJECT_LOG.md). The roadmap order is unchanged, so no ADR was needed.

- **P1 — Deploy a thin slice to Azure right after M2 (swap M3 and M4). → Declined.** Deploy only after the
  workflow is built and evaluated (M1–M3). Original reasoning, kept for the record: A live URL with XML invoices (fully
  deterministic, tested on official data) makes the pilot possible about one milestone earlier. The LLM path is
  labelled "beta" until the M3 gate exists. *Cost:* Azure spending starts earlier (a few € per month in dev).
  *Risk:* LLM quality without a gate, mitigated by review-before-export.
- **P2 — Run interviews during M1, not after. → Adopted, then deferred on 2026-11-24.** The owner can't run
  interviews right now. Impact:
  - M2 keeps its planned priorities. They follow the law and the official formats (reading XML, the official
    validator, VAT and duplicate checks), so they don't depend on interview answers.
  - Choices that did depend on the interviews stay at their safe defaults: accountant export as ZIP + CSV
    ([ADR-0009](docs/decisions/0009-accountant-export-zip-and-csv-first.md)), no DATEV format yet, both languages.
  - The interviews (or a short questionnaire to the same people) must happen **before M5**, because M5 onboards
    pilot users anyway. Until then, risks U1 and U2 stay open.
  - German UI tone was decided without interviews: informal "du" (owner, 2026-11-24).
- **Split M2 into M2a and M2b (decided 2026-11-24, with the owner).** Two reviewable PRs, and the paid Azure OpenAI
  part starts only after the deterministic part works. The order of milestones is unchanged.
- **P3 — Make the "PDF vs. XML mismatch" check a headline feature. → Adopted.** It is legally grounded (F15), rare in free
  viewers, and easy to explain.

## 5. Proposed improvements (engineering depth and credibility)

| Idea | Adds | Effort |
|---|---|---|
| Verification-based confidence for LLM fields (ADR-0006) | Explainable AI quality instead of "trust the model" | in M2 scope |
| Public eval report + model card per extractor | Evidence-based quality claims | S (M3) |
| LLM ops metrics: tokens, cost, latency per document in App Insights | Production LLM monitoring | S (M5) |
| Supply-chain basics: Dependabot, gitleaks, Trivy image scan, SBOM, signed images (cosign) | Security maturity at near-zero cost | S (M1/M4) |
| OpenAPI contract check between API and web client | Typed end-to-end contract | S (M1) |
| Availability test + simple status page | Real uptime numbers | S (M5) |
| Incident post-mortem template + runbooks | Operational maturity | S (M5) |
| Feature flag to switch extraction providers per org | Safe A/B comparison (Azure OpenAI vs. fine-tuned model) | M; not built: the offline comparison settled it (ADR-0035) |
| "Supplier should have sent an e-invoice" hint for 2027/2028 (F9, F10) | Timely, legally grounded value | S (M2/M6) |
| Tenant-isolation property tests (generated cross-tenant requests) | Strong security evidence | S (M1) |

## 6. Working rules

How this project is run, so that every claim stays checkable:
1. **Explain before building:** for anything non-trivial, write what/how, the options, the choice and why, and the
   limits before the code. Significant choices get an ADR (ADR-0001).
2. **Verify, don't assume:** run code and tests before claiming something works. Cite official documentation for
   standards, laws, cloud services and libraries. Every number in README/docs points to evidence.
3. **Change rule:** when an earlier decision turns out wrong, stop, explain the options and impact, write a
   **superseding ADR**, re-plan here, log it, and change the code under the protection of the existing tests.
4. **Simple code:** typed Python with Pydantic at boundaries, TypeScript strict, small modules, well-known
   libraries, no speculative abstractions.
5. **Privacy & safety:** EU only; no invoice content in logs; no secrets in git; only official test data and
   synthetic data until the pilot is legally ready; the LLM never writes SQL or data.
6. **Cost:** free tiers first; paid where it clearly adds value; estimate shared before creating; budget alerts
   from the first deployment.
7. **Git:** one branch per milestone, Conventional Commits, one PR per milestone.
