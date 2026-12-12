# Invoklar (formerly Belegfluss)

**A bilingual (German / English) e-invoice inbox for freelancers and small businesses in Germany.**

> **Renamed on 2026-12-12:** another company uses "Belegfluss" for a product in the same field, so the product is
> now called Invoklar ([ADR-0040](docs/decisions/0040-renamed-to-invoklar-before-launch.md)). The repository, the
> code and the Azure resources keep the codename `belegfluss`; the history below uses the old name.

> **Status: live for a free pilot: [Belegfluss](https://web.proudsmoke-e66602ef.northeurope.azurecontainerapps.io)
> (German and English; sign in with a one-time code by email).** M5b (2026-12-04) added what real users need:
> Impressum, privacy policy, terms with a data processing agreement, and self-service export and deletion. M6a
> (2026-12-07) added invoices by email: a secret forwarding address per inbox, a headless n8n that scales to zero,
> and Key Vault. It is verified on dev with simulated emails, and it goes live with the mail domain before the public
> launch (M10). M6b (2026-12-07) added emails from Belegfluss through Azure Communication Services, keyless: a
> daily "needs your check" note and a monthly download link for the accountant, each address confirmed first. It
> was checked on dev with real emails and goes on in prod with the domain. The pilot is paused until then ([ADR-0029](docs/decisions/0029-build-before-recruiting-pilot-paused.md)).
> Dev and prod run on Azure (Container Apps, North Europe), created with
> Terraform and released by GitHub Actions without any secret; prod gets the images dev tested, after an approval.
> Traces, alerts and a dashboard in Application Insights (M5a). XRechnung and ZUGFeRD invoices are read exactly and
> checked by the official KoSIT validator. Plain PDFs and photos are read by AI (Azure OpenAI, EU Data Zone,
> keyless), every value is checked by code, and a person confirms it. Approved documents are exported for the
> accountant. AI reading is measured on 206 labelled documents, and a CI gate blocks changes that make it worse.
> M7 (2026-12-10) fine-tuned a small open model (Qwen3-VL-2B, LoRA, on a free Kaggle GPU, public on Hugging Face)
> and served it with vLLM. It beats the API on layouts it trained on and ties on new ones, but it is 4.5× slower,
> costs more, and its mistakes slip past the checks, so the product keeps `gpt-5.4-mini`
> ([ADR-0035](docs/decisions/0035-open-model-not-in-prod.md)).
> M9 (2026-12-11) hardened it:
> - row-level security in the database, failing closed
> - every route tested for isolation
> - an [OWASP ASVS 5.0 Level 1 review](docs/security/asvs-l1.md), with weekly ZAP scans
> - retention per organisation and an activity view
> - an [EU AI Act assessment](docs/legal/eu-ai-act.md)
> - a tested database restore
> - a load test
>
> M8 (2026-12-11) ran Belegfluss on AKS next to dev: one Helm chart with 50 tests, Terraform, workload identity
> and KEDA. It measured 0 failed of 9,602 requests during a rolling release, an exact 90/10 canary, a second node
> added under load, and the worker going from 0 to 3 copies in 13 s. Then it was torn down: about €160 a month idle
> against €0 on Container Apps ([ADR-0037](docs/decisions/0037-aks-torn-down-container-apps-stay.md)).
> See [PLAN.md](PLAN.md) and the milestones [M1](docs/milestones/M1.md), [M2a](docs/milestones/M2a.md),
> [M2b](docs/milestones/M2b.md), [M3](docs/milestones/M3.md), [M4a](docs/milestones/M4a.md), [M4b](docs/milestones/M4b.md),
> [M5a](docs/milestones/M5a.md), [M5b](docs/milestones/M5b.md), [M6a](docs/milestones/M6a.md), [M6b](docs/milestones/M6b.md),
> [M7](docs/milestones/M7.md), [M8](docs/milestones/M8.md), [M9a](docs/milestones/M9a.md), [M9b](docs/milestones/M9b.md).

## The problem

Since **1 January 2025** every business in Germany must be able to **receive** structured e-invoices (XRechnung,
ZUGFeRD). Issuing them becomes mandatory step by step until **1 January 2028**
([research, F7–F10](docs/research/einvoicing.md#8-verified-facts)). Meanwhile the inbox stays mixed for years:
XML files that need extra viewer software to read, hybrid PDFs whose embedded XML is the legally leading part
(F15), plain PDFs, and photos of receipts. Many documents are exempt and will never be e-invoices (F11–F13).

*Our hypothesis, to be tested in [user interviews](docs/research/user-interviews.md):* freelancers and small
businesses still sort this mix and pass it to their accountant largely by hand, and they can't easily tell whether
an invoice is correct.

## What Belegfluss will do

1. Receive invoices: upload, and email forwarding (built in M6a; live with the mail domain in M10).
2. Read structured e-invoices (XRechnung UBL/CII, ZUGFeRD/Factur-X) **directly from the XML**.
3. Extract data from plain PDFs and images with an LLM pipeline. Every extracted field is checked by code, and
   uncertain fields go to a human review step.
4. Validate with the **official KoSIT validator** plus plain business checks (VAT maths, duplicates, missing
   fields, PDF-vs-XML mismatch), and explain problems in simple German or English.
5. Show a readable view of each invoice.
6. Export approved invoices for the accountant: originals + CSV first, more formats if accountants need them. A
   monthly download link by email (built in M6b; live in prod with the mail domain in M10).
7. Dashboard: totals, VAT, open items, problems found.

Not in scope: sending invoices, payments, bookkeeping, tax advice.

## Screenshots (M2a and M2b, local, synthetic test invoices)

| | |
|---|---|
| ![Inbox with read invoices and their status](docs/milestones/evidence/m2a-01-inbox-en.jpg) | ![A wrong total explained](docs/milestones/evidence/m2a-02-wrong-total-en.jpg) |
| Inbox: supplier, number, date, amount and status, read from the e-invoices | A wrong total: the official rules, explained in plain language |
| ![ZUGFeRD PDF whose visible number differs from the XML](docs/milestones/evidence/m2a-05-pdf-xml-mismatch-de.jpg) | ![Invoice view](docs/milestones/evidence/m2a-03-invoice-view-en.jpg) |
| ZUGFeRD: the visible PDF shows a different invoice number than the XML (German) | The invoice as read from the XML |
| ![Plain PDF read by AI: the wrong VAT amount caught by code](docs/milestones/evidence/m2b-02-wrong-vat-findings-en.jpg) | ![Review form for AI-read fields](docs/milestones/evidence/m2b-03-review-form-en.jpg) |
| A plain PDF read by AI: the misprinted VAT is caught by code, not by the model | Every AI-read field can be checked and corrected before approval |

## Design

- [Architecture](docs/ARCHITECTURE.md): components, data flow, where the LLM is and isn't used, Azure services,
  security/GDPR boundaries
- [Decisions (ADRs)](docs/decisions/README.md)
- [E-invoicing research](docs/research/einvoicing.md): verified facts with official sources, and a hands-on run of
  the official validator ([evidence](docs/research/evidence/validator-smoke-2026-11-23.txt))
- [User interview guide](docs/research/user-interviews.md)

Planned stack: Next.js + TypeScript, FastAPI + PostgreSQL, KoSIT validator, Azure (Container Apps → AKS, Azure
OpenAI in the EU data zone, Blob/Queue, Key Vault, Managed Identity, Entra External ID), Terraform, GitHub Actions.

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

## Results

Measured on a labelled set, not on real users yet (usage comes with the pilot, M5c). Every number links to evidence.

| What | Result | Evidence |
|---|---|---|
| AI reading, held-out test set (127 documents: official test-file renders, synthetic layouts, photos, scans) | **71.7 %** of documents fully right (95 % CI 63.3–78.8 %); 10 of 13 fields 95–99 %, due date 93.7 %, IBAN 89.0 %, seller VAT ID 83.5 %. A repeat run scored 74.8 % | [M3 report](eval/reports/test-final.md), [repeat](eval/reports/test-repeat.md) |
| Same set read by Azure Document Intelligence `prebuilt-invoice` | 47.2 % (95 % CI 38.8–55.9 %) | [M3 report](eval/reports/test-final.md) |
| Cost and speed per document (AI reading) | $0.0054, 2.9 s median | [M3](docs/milestones/M3.md#results-evidence) |
| Fine-tuned open model (Qwen3-VL-2B + LoRA, vLLM on one T4), same test set | **85.0 %** (95 % CI 77.8–90.2 %), 13.2 s median. Its layouts were all in training | [M7 comparison](eval/reports/m7-comparison.md) |
| New layouts the model never saw (47 documents) | fine-tuned **89.4 %**, `gpt-5.4-mini` **89.4 %**; the checks flagged 0 of the fine-tuned model's 5 mistakes and 4 of the API's 5 | [M7 comparison](eval/reports/m7-comparison.md) |
| Regression gate | a deliberate parsing bug dropped accuracy to 3.1 % and the PR was blocked | [PR #10](https://github.com/LomadaDharmateja/belegfluss/pull/10) |
| Rolling release on AKS (M8), every api and web copy replaced under 40 requests a second | **0 failed of 9,602** requests; release 69 s | [M8](docs/milestones/M8.md#results-evidence), [k6 summary](docs/milestones/m8/rollout-k6-summary.json) |
| Restore drill (M9b): point-in-time restore of the database as a temporary server | **8.1 min**, row counts equal in all six tables; a deleted file back from soft delete in 2.9 s | [M9 checks](docs/milestones/m9/azure-checks.md) |
| Load test of dev (M9b), about 90 requests a second for 5 minutes, targets stated in advance | API p95 78–148 ms in every run (target < 400 ms) ✅; web p95 359 ms with two warm copies ✅, **3.5 s from zero copies ❌** (one 0.25-vCPU copy until the second starts); 0 failed requests | [M9b](docs/milestones/M9b.md#results-evidence) |
| Autoscaling on AKS (M8), load up to 300 requests a second | web 2 → 6 copies, a second node Ready about 70 s after a pod no longer fit, both removed afterwards; 0 failed of 154,198 | [M8](docs/milestones/M8.md#results-evidence), [scaling log](docs/milestones/m8/hpa-scaling.log) |

The set is cleaner than real mail, so treat these numbers as an upper bound until consented pilot invoices exist.
Test results and screenshots per milestone: [M1](docs/milestones/M1.md#test-results-evidence),
[M2a](docs/milestones/M2a.md#test-results-evidence), [M2b](docs/milestones/M2b.md#test-results-evidence),
[M3](docs/milestones/M3.md#results-evidence), [M7](docs/milestones/M7.md#results-evidence).

## Privacy and your data

Checked on dev and prod at the end of M5b ([claims audit](docs/milestones/M5b.md#claims-audit-end-of-m5b)):
- **EU only:** the apps, database and files are in Azure North Europe (Ireland), and AI reading runs in the EU
  Data Zone.
- **Your data is yours:** Settings → Your data downloads everything (originals unchanged, plus `data.json`) or
  deletes the account at once. Backups and deleted files expire after 7 days.
- **No tracking in the browser:** Belegfluss sets no cookie except the language you choose, and the sign-in session
  lives only in the open tab, so there is no cookie banner.
- **Logs without content:** telemetry holds IDs, paths and durations, never file names or invoice content
  (tested), and IP addresses are masked.
- **Research use only with consent:** an optional box, unticked by default, that you can withdraw at any time.
- **Legal pages** (German binding, English translation) are linked on every page: Impressum, Datenschutz,
  Nutzungsbedingungen with the AVV. They are careful drafts, not legal advice: [open points](docs/legal/README.md).

## Project docs

[PLAN.md](PLAN.md) · [Project log](docs/PROJECT_LOG.md) · [Milestones](docs/milestones/) · [Costs](docs/COSTS.md) ·
[Runbooks](docs/runbooks/) · [Incidents](docs/incidents/) · [Third-party components](docs/THIRD_PARTY.md)

## Licence

[MIT](LICENSE) for the code in this repository. Third-party components keep their own licences ([docs/THIRD_PARTY.md](docs/THIRD_PARTY.md)).
Security reports: [SECURITY.md](SECURITY.md).
