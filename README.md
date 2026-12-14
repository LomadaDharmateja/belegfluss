# Invoklar (formerly Belegfluss)

**A bilingual (German / English) e-invoice inbox for freelancers and small businesses in Germany.**

**Live: [app.invoklar.de](https://app.invoklar.de)** · a free pilot · sign in with a one-time code by email, no
password.

![An XRechnung whose total doesn't add up: the official validator rejects it, and Invoklar explains the rule](docs/launch/gifs/invoklar-1-wrong-total-explained.gif)

*Recorded on prod on 2026-12-14 with an official KoSIT test invoice whose total was changed by hand.*

> **Renamed on 2026-12-12:** another company uses "Belegfluss" for a product in the same field, so the product is
> now Invoklar ([ADR-0040](docs/decisions/0040-renamed-to-invoklar-before-launch.md)). The repository, the code and
> the Azure resources keep the codename `belegfluss`, and older documents use the old name.

## The problem

Since **1 January 2025** every business in Germany must be able to **receive** structured e-invoices (XRechnung,
ZUGFeRD). Issuing them becomes mandatory step by step until **1 January 2028**
([research, F7–F10](docs/research/einvoicing.md#8-verified-facts)). Meanwhile the inbox stays mixed for years:
XML files that need extra viewer software to read, hybrid PDFs whose embedded XML is the legally leading part
(F15), plain PDFs, and photos of receipts. Many documents are exempt and will never be e-invoices (F11–F13).

*Our hypothesis, still to be tested with real users in the pilot:* freelancers and small businesses sort this mix
and pass it to their accountant largely by hand, and they can't easily tell whether an invoice is correct.

## What it does

1. **Collects invoices** by upload, or by forwarding emails to a secret address per inbox.
2. **Reads e-invoices exactly** (XRechnung UBL and CII, ZUGFeRD / Factur-X) from the XML, without AI, and checks
   them with the **official KoSIT validator**.
3. **Reads plain PDFs and photos with AI** (`gpt-5.4-mini`, Azure OpenAI in the EU Data Zone). Code then checks
   every value (VAT maths, values not in the document's text, duplicates), and a person approves it.
4. **Explains problems** in plain German or English.
5. **Hands approved documents to the accountant:** the originals, unchanged, plus a summary table, as a ZIP or as a
   monthly download link by email.
6. **Says how often the AI is wrong** on its [help page](https://app.invoklar.de/hilfe) (EU AI Act, AI literacy).

Not in scope: sending invoices, payments, bookkeeping, tax advice.

## See it work

Recorded on prod on 2026-12-14 with test invoices only.

| | |
|---|---|
| ![A plain PDF read by AI, checked field by field, then approved](docs/launch/gifs/invoklar-2-ai-read-review-approve.gif) | ![The same app in German, and the help page on AI reading](docs/launch/gifs/invoklar-3-german-and-ai-help.gif) |
| A synthetic PDF read by AI: every field shown for checking, then approved | The same app in German, and the help page that says where the AI fails |

Earlier screenshots, taken locally in M2: [M2a](docs/milestones/M2a.md), [M2b](docs/milestones/M2b.md).

## Results

Measured on a labelled set and on prod checks, not on real users yet (usage comes with the pilot). Every number
links to its evidence.

| What | Result | Evidence |
|---|---|---|
| AI reading, held-out test set (127 documents: official test-file renders, synthetic layouts, photos, scans) | **71.7 %** of documents fully right (95 % CI 63.3–78.8 %); 10 of 13 fields 95–99 %, due date 93.7 %, IBAN 89.0 %, seller VAT ID 83.5 %. A repeat run scored 74.8 % | [M3 report](eval/reports/test-final.md), [repeat](eval/reports/test-repeat.md) |
| Same set read by Azure Document Intelligence `prebuilt-invoice` | 47.2 % (95 % CI 38.8–55.9 %) | [M3 report](eval/reports/test-final.md) |
| Cost and speed per document (AI reading) | $0.0054, 2.9 s median | [M3](docs/milestones/M3.md#results-evidence) |
| Fine-tuned open model (Qwen3-VL-2B + LoRA, vLLM on one T4), same test set | **85.0 %** (95 % CI 77.8–90.2 %), 13.2 s median. Its layouts were all in training | [M7 comparison](eval/reports/m7-comparison.md) |
| New layouts the model never saw (47 documents) | fine-tuned **89.4 %**, `gpt-5.4-mini` **89.4 %**; the checks flagged 0 of the fine-tuned model's 5 mistakes and 4 of the API's 5. The product keeps the API | [M7 comparison](eval/reports/m7-comparison.md), [ADR-0035](docs/decisions/0035-open-model-not-in-prod.md) |
| Regression gate | a deliberate parsing bug dropped accuracy to 3.1 % and the PR was blocked | [PR #10](https://github.com/LomadaDharmateja/belegfluss/pull/10) |
| Rolling release on AKS (M8), every api and web copy replaced under 40 requests a second | **0 failed of 9,602** requests; release 69 s | [M8](docs/milestones/M8.md#results-evidence), [k6 summary](docs/milestones/m8/rollout-k6-summary.json) |
| Autoscaling on AKS (M8), load up to 300 requests a second | web 2 → 6 copies, a second node Ready about 70 s after a pod no longer fit, both removed afterwards; 0 failed of 154,198 | [M8](docs/milestones/M8.md#results-evidence), [scaling log](docs/milestones/m8/hpa-scaling.log) |
| Restore drill (M9b): point-in-time restore of the database as a temporary server | **8.1 min**, row counts equal in all six tables; a deleted file back from soft delete in 2.9 s | [M9 checks](docs/milestones/m9/azure-checks.md) |
| Load test of dev (M9b), about 90 requests a second for 5 minutes, targets stated in advance | API p95 78–148 ms in every run (target < 400 ms) ✅; web p95 359 ms with two warm copies ✅, **3.5 s from zero copies ❌** (one 0.25-vCPU copy until the second starts); 0 failed requests | [M9b](docs/milestones/M9b.md#results-evidence) |
| Invoices by email on prod (M10b), a real email from Gmail | the first one exposed a bug (Gmail marks every attachment like an inline logo); after the fix the invoice was read and checked, and the same file again created no duplicate | [M10](docs/milestones/M10.md#results-evidence), [PR #68](https://github.com/LomadaDharmateja/belegfluss/pull/68) |
| Emails out on prod (M10b), from `mail.invoklar.de` | landed in the Gmail inbox with SPF and DKIM passing; M6b's Azure-managed sender always landed in spam | [M10](docs/milestones/M10.md#results-evidence) |
| Cold start on prod (everything scales to zero) | first visit after a quiet period: web 30.5 s, API 31 s, most of it pulling the images. Staying at zero (€0 when idle) was a choice; the start page wakes the API in the background | [M10](docs/milestones/M10.md#results-evidence) |
| Cost of the whole project | **about €10.2**: Azure €4.26 until 2026-12-12 (€3.28 of it AI tokens) plus the domain at €5.97 | [COSTS.md](docs/COSTS.md) |

The test set is cleaner than real mail, so treat the accuracy numbers as an upper bound until consented pilot
invoices exist. Photos and scans are the weak spot: 0 of 13 photographed or scanned official test invoices were fully
right ([M3 report](eval/reports/test-final.md)).

## How it runs

```mermaid
flowchart LR
    you["You, in the browser"] --> web["web: Next.js, TypeScript<br/>app.invoklar.de"]
    box["Your mailbox"] -- forward --> mg["Mailgun, EU region<br/>in.invoklar.de"] --> n8n["n8n, headless"] --> api
    web --> api["api: FastAPI"]
    api -- queue --> worker["worker"]
    worker --> val["KoSIT validator"]
    worker --> aoai["Azure OpenAI<br/>EU Data Zone"]
    api --> pg[("PostgreSQL<br/>row-level security")]
    worker --> pg
    api -- "confirmations, notes,<br/>monthly links" --> acs["Azure Communication Services<br/>mail.invoklar.de"]
```

- **Azure Container Apps in North Europe,** dev and prod, every resource in Terraform. Everything scales to zero.
- **No secrets in the apps:** a managed identity for the database, storage, the queue, the registry and Azure
  OpenAI; GitHub Actions signs in with OIDC. Key Vault holds only the two keys a managed identity can't replace.
- **Each release:** images built once, scanned and pinned by digest; migrations as a job; a smoke test per
  environment; prod gets the images dev tested, after an approval.
- **Monitoring:** OpenTelemetry traces from upload to validator, model and database, without invoice content;
  alerts and a dashboard in Application Insights.

Details: [Architecture](docs/ARCHITECTURE.md) · [Decisions (ADRs)](docs/decisions/README.md) ·
[E-invoicing research](docs/research/einvoicing.md) · [Costs](docs/COSTS.md)

## Privacy and your data

Checked on dev and prod at the end of M5b ([claims audit](docs/milestones/M5b.md#claims-audit-end-of-m5b)), and for
email in M10b:
- **EU only:** the apps, database and files are in Azure North Europe (Ireland), AI reading runs in the EU Data
  Zone, and Mailgun receives forwarded emails in its EU region.
- **Your data is yours:** Settings → Your data downloads everything (originals unchanged, plus `data.json`) or
  deletes the account at once. Backups and deleted files expire after 7 days.
- **No tracking in the browser:** Invoklar sets no cookie except the language you choose, and the sign-in session
  lives only in the open tab, so there is no cookie banner.
- **Logs without content:** telemetry holds IDs, paths and durations, never file names or invoice content
  (tested), and IP addresses are masked.
- **Forwarded emails aren't stored by Mailgun:** the route forwards and stores nothing; its log offers no copy
  (checked on 2026-12-14).
- **Research use only with consent:** an optional box, unticked by default, that you can withdraw at any time.
- **Legal pages** (German binding, English translation) are linked on every page: Impressum, Datenschutz,
  Nutzungsbedingungen with the AVV. They are careful drafts, not legal advice: [open points](docs/legal/README.md).

## How it was built

Eleven milestones, each with a plain explanation, the technical details, interview notes and a claims audit:

| Milestone | What it added |
|---|---|
| [M0](docs/milestones/M0.md) | Verified research on e-invoicing, the architecture, the first ADRs |
| [M1](docs/milestones/M1.md) | Monorepo, FastAPI + PostgreSQL + Next.js (DE/EN), sign-in, upload, Docker Compose, CI |
| [M2a](docs/milestones/M2a.md), [M2b](docs/milestones/M2b.md) | E-invoices read from the XML and checked by the official validator; AI reading checked by code; review, approval, export |
| [M3](docs/milestones/M3.md) | 206 labelled documents, a field-level accuracy report, a CI gate |
| [M4a](docs/milestones/M4a.md), [M4b](docs/milestones/M4b.md) | Azure with Terraform, keyless; releases from dev to prod after an approval |
| [M5a](docs/milestones/M5a.md), [M5b](docs/milestones/M5b.md) | Traces, alerts and a dashboard; Impressum, privacy policy, terms, export and deletion |
| [M6a](docs/milestones/M6a.md), [M6b](docs/milestones/M6b.md) | Invoices by email (Mailgun → n8n → API); emails out with Azure Communication Services |
| [M7](docs/milestones/M7.md) | A LoRA fine-tune of a small open model, served with vLLM, compared with the API, and kept out of prod |
| [M8](docs/milestones/M8.md) | AKS with Helm and KEDA, measured, then torn down to save about €160 a month |
| [M9a](docs/milestones/M9a.md), [M9b](docs/milestones/M9b.md) | Row-level security, an OWASP ASVS Level 1 review, ZAP scans, the EU AI Act assessment, a restore drill, a load test |
| [M10](docs/milestones/M10.md) | The rename, the domain, email in and out on prod, the launch |

The story, including what went wrong and what changed: [the write-up](docs/launch/write-up.md).
[PLAN.md](PLAN.md) · [Project log](docs/PROJECT_LOG.md) · [Runbooks](docs/runbooks/) · [Incidents](docs/incidents/) ·
[Third-party components](docs/THIRD_PARTY.md)

## How to run (local)

Requirements: Docker. For development without Docker: [uv](https://docs.astral.sh/uv/) and Node 24 with
Corepack (pnpm).

```bash
cp .env.example .env          # optional: sign-in values from docs/setup/entra-external-id.md
docker compose up --build     # web http://localhost:3000 · API http://localhost:8000/docs
```

Without the sign-in values the app runs, but shows "sign-in not configured". AI reading of plain PDFs and photos is
off by default; switching it on needs an Azure OpenAI resource ([setup](docs/setup/azure-openai-dev.md)).

| Part | Checks |
|---|---|
| API (`apps/api`) | `uv run ruff check . && uv run mypy src && uv run pytest` (tests start PostgreSQL 18 and Azurite containers) |
| Web (`apps/web`) | `pnpm lint && pnpm build && pnpm typecheck && pnpm test && pnpm test:e2e` |
| API contract | after an API change: `uv run python -m belegfluss.openapi_export ../web/src/api/openapi.json`, then `pnpm gen:api` |

CI runs all of this on every pull request, plus a Docker Compose smoke test and a secret scan.

## Licence

[MIT](LICENSE) for the code in this repository. Third-party components keep their own licences ([docs/THIRD_PARTY.md](docs/THIRD_PARTY.md)).
Security reports: [SECURITY.md](SECURITY.md).
