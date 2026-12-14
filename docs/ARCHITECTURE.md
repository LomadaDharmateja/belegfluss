# Invoklar (formerly Belegfluss) — Architecture

> **Status:** agreed design from M0 (2026-11-23). It covers all milestones M1–M10. Decisions are recorded as ADRs in
> [`docs/decisions/`](decisions/): 0001–0009 accepted on 2026-11-23, 0010–0013 on 2026-11-24. Facts about e-invoicing come from
> [research/einvoicing.md](research/einvoicing.md) (fact IDs like F15).
> This document is kept current. When a milestone changes the design, it is updated together with a superseding ADR.
> **Built:** M1–M10 ([PLAN.md](../PLAN.md)); live on prod at `https://app.invoklar.de` since 2026-12-14 (M10b). The
> product was renamed from Belegfluss to Invoklar before the launch; code, packages and Azure resources keep the
> codename ([ADR-0040](decisions/0040-renamed-to-invoklar-before-launch.md)). Sections marked "as built" describe
> the running code; the rest is design.

## 1. Goals and constraints

| Quality goal | What it means here |
|---|---|
| **Correct where it matters** | Legal-facing results (parsing, validation, totals, VAT) are **deterministic and tested**. The LLM is used only where no structured data exists, and its output is always checked |
| **Explainable** | Every problem shown to a user has a code, a plain-language explanation (DE/EN) and the field it refers to |
| **Privacy by design (GDPR)** | Invoices are personal and business data: EU region only, encryption, tenant isolation, audit log, deletion and export, no invoice content in logs |
| **Cheap to run** | Scale-to-zero where possible, smallest sensible SKUs, budget alerts. Target: a few euros per month in dev |
| **Simple code** | Small modules with one job, boring libraries, official tools instead of custom re-implementations |
| **Evolvable** | XRechnung 4.0 (expected spring 2027, F27), the transition deadlines in 2027/2028 and new export formats must not need a redesign |

Non-goals (for now): sending invoices, payments, bookkeeping (choosing accounts), tax advice, GoBD-certified archiving.

## 2. System context

```mermaid
flowchart LR
    user["Freelancer / small business<br/>(browser, DE or EN)"]
    acct["Accountant<br/>(Steuerberater)"]
    supplier["Suppliers<br/>(send XML, ZUGFeRD, PDF, paper)"]
    mail["Email inbox<br/>(forwarding, M6)"]
    bf["Belegfluss"]
    aoai["Azure OpenAI<br/>(EU Data Zone)"]
    datev["Accountant's tools<br/>(DATEV etc.)"]

    supplier -- invoices --> user
    supplier -- invoices --> mail
    user -- "upload, review, approve" --> bf
    mail -- "forwarded invoices" --> bf
    bf -- "unstructured documents only" --> aoai
    bf -- "ZIP + CSV export" --> acct
    acct -- imports --> datev
```

## 3. Components

```mermaid
flowchart TB
    subgraph client["Browser"]
        web["Web app<br/>Next.js + TypeScript<br/>DE/EN"]
    end
    subgraph app["Application (containers)"]
        api["API<br/>FastAPI"]
        worker["Worker<br/>same Python package"]
        validator["Validator<br/>KoSIT daemon (Java)<br/>internal only"]
        n8n["Automation: n8n<br/>headless, workflows from git (M6a)"]
        llmsrv["Self-hosted model<br/>vLLM on a T4 (M7, off)"]
    end
    subgraph data["Data (EU region)"]
        pg[("PostgreSQL<br/>metadata, fields,<br/>findings, audit log")]
        blob[("Blob storage<br/>original files,<br/>immutable")]
        queue[["Queue<br/>processing jobs"]]
    end
    subgraph ext["External services"]
        idp["Entra External ID<br/>(sign-in)"]
        aoai["Azure OpenAI<br/>(EU Data Zone)"]
        mailgun["Mailgun, EU region<br/>(receives forwarded invoices)"]
        kv["Key Vault<br/>(two keys, M6a)"]
        acs["Azure Communication Services<br/>Email, data location Europe (M6b)"]
    end

    web -- "HTTPS + access token" --> api
    web -- "sign-in (OIDC)" --> idp
    api --> pg
    api --> blob
    api -- enqueue --> queue
    queue -- dequeue --> worker
    worker --> pg
    worker --> blob
    worker -- "POST XML" --> validator
    worker -- "LLM extraction" --> aoai
    worker -. "M7 experiment, not used (ADR-0035)" .-> llmsrv
    mailgun -- "signed POST per email" --> n8n
    n8n -- "one call per attachment<br/>(automation key)" --> api
    n8n -. "reads its key" .-> kv
    api -. "reads keys" .-> kv
    api -- "confirmations, daily notes,<br/>monthly links (managed identity)" --> acs
```

| Component | One job | Technology | From | Azure service (M4+) | AKS (M8) |
|---|---|---|---|---|---|
| Web app | UI: inbox, invoice view, review, export, settings; DE/EN | Next.js, TypeScript strict, typed API client generated from OpenAPI | M1 | Container Apps (external ingress) | Deployment + HPA + PDB, HTTPRoute `/` |
| API | Auth check, upload, read models, review/approve, export, deletion/export of user data | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic | M1 | Container Apps (external ingress) | Deployment + HPA + PDB, HTTPRoute `/api` (canary by weight) |
| Worker | Process one document: classify → parse/extract → validate → check → save | Same Python package, different entrypoint | M2 | Container Apps, KEDA `azure-queue` scale rule, min 0 | Deployment + KEDA ScaledObject |
| Validator | Official XRechnung/EN 16931 validation | KoSIT validator v1.6.x daemon + official config, **no own code** | M2 | Container Apps, **internal ingress only** | Deployment + ClusterIP + NetworkPolicy |
| PostgreSQL | Source of truth for everything except file bytes | PostgreSQL | M1 | Database for PostgreSQL Flexible Server | same (managed, outside cluster) |
| Blob storage | Original files exactly as received (by SHA-256) | Azurite locally | M1 | Storage Account (Blob) | same |
| Queue | "Process document X" jobs | Azurite locally | M2 | Storage Account (Queue) | same |
| Identity | Sign-in, user accounts | Entra External ID (OIDC) | M1 | Entra External ID tenant | same |
| LLM | Extract fields from unstructured PDFs/images | Azure OpenAI, structured output | M2 | Azure OpenAI (Data Zone Standard, EU) | same |
| Secrets | The few secrets that Managed Identity can't replace: the automation key and Mailgun's signing key | — | M6a | Key Vault (RBAC), read through Container Apps secret references with managed identity | not moved in M8 (n8n stayed on Container Apps) |
| Telemetry | Traces, metrics, logs (no invoice content) | OpenTelemetry | M4/M5 | Application Insights / Azure Monitor | same |
| Automation | Email ingestion (M6a) | n8n 3.x, headless, workflows baked into the image from git ([ADR-0030](decisions/0030-n8n-headless-workflows-from-git-key-vault.md)) | M6a | Container Apps, external ingress (webhook), min 0 / max 1, own identity | not moved in M8 |
| Email out | Confirmation emails (double opt-in), a daily "needs your check" note, the accountant's monthly download link. Sent by the API and the sweep job, not n8n ([ADR-0032](decisions/0032-email-out-azure-communication-services.md)) | `azure-communication-email`, the app's managed identity, a custom role that can only send | M6b | Azure Communication Services Email; prod sends from `mail.invoklar.de` since M10b | same |
| Self-hosted model | Fine-tuned Qwen3-VL-2B for extraction, an experiment: not in the product ([ADR-0035](decisions/0035-open-model-not-in-prod.md)) | vLLM 0.34 (OpenAI-compatible API), public weights on Hugging Face | M7 | Container Apps serverless T4 in Sweden Central (`gpu.tf`, dev only, off: no GPU quota, [ADR-0034](decisions/0034-comparison-on-kaggle-no-azure-gpu-quota.md)); measured on Kaggle's T4 | GPU node pool (optional) |

## 4. Processing pipeline (one document)

```mermaid
flowchart TD
    A["Document arrives<br/>(upload or email)"] --> B["Store original bytes in Blob<br/>key = SHA-256"]
    B --> C{"Same SHA-256<br/>already in this org?"}
    C -- yes --> C1["Mark as exact duplicate"]
    C -- no --> D{"What is it?"}
    D -- "UBL or CII XML" --> E["Parse XML<br/>(deterministic)"]
    D -- "PDF with embedded XML<br/>(ZUGFeRD / Factur-X)" --> F["Extract embedded XML<br/>and parse it (leading part, F15)<br/>+ read PDF text for comparison"]
    D -- "Plain PDF, scan, photo" --> G["LLM extraction<br/>(structured output)"]
    E --> H["Normalise to one invoice model<br/>(EN 16931 business terms, BT-n)"]
    F --> H
    G --> G2["Verify LLM output:<br/>schema, formats, maths,<br/>text presence"] --> H
    H --> V{"Structured<br/>source?"}
    V -- yes --> V1["Official validator<br/>(KoSIT)"]
    V -- no --> K
    V1 --> K["Business checks:<br/>VAT maths, duplicates,<br/>mandatory fields, PDF vs XML,<br/>profile not an e-invoice"]
    K --> L["Findings with code,<br/>severity, DE/EN explanation"]
    L --> M{"Errors or<br/>uncertain fields?"}
    M -- yes --> N["Status: needs your check"]
    M -- no --> O["Status: ready"]
    N --> P["User reviews / corrects<br/>(every change audited)"]
    P --> O
    O --> Q["User approves"] --> R["Export for accountant<br/>(ZIP originals + CSV)"]
```

Key rules:
- **The original file is never modified.** Everything else is derived data and can be recomputed (e.g. after a
  validator update).
- **Re-processing is safe**: the worker is idempotent per document and version (parser/validator/model version are
  stored with each result).
- **Nothing is exported unless a human approved it.**
- **An AI-read document always needs a person's check** (as built in M2b,
  [ADR-0016](decisions/0016-ai-extraction-azure-openai-verified-by-code.md)). Approving with open errors needs an
  explicit, audited acknowledgement ([ADR-0017](decisions/0017-review-approval-and-export.md)).

### 4.1 Upload → result (sequence)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Web app
    participant A as API
    participant B as Blob
    participant D as PostgreSQL
    participant Q as Queue
    participant K as Worker
    participant V as Validator

    U->>W: drop file(s)
    W->>A: POST /documents (multipart, bearer token)
    A->>A: check token, org membership, file type and size
    A->>B: put original (key = sha256)
    A->>D: insert document (status = received), audit event
    A->>Q: enqueue {document_id}
    A-->>W: 201 Created {document, status = received}
    Q->>K: deliver message
    K->>D: lock document, status = processing
    K->>B: read original
    K->>K: classify, parse or extract, normalise
    K->>V: POST XML (internal network)
    V-->>K: 200 / 406 + report XML
    K->>K: business checks, map findings
    K->>D: save invoice, fields and findings, then status = ready or needs_review
    W->>A: GET /documents/{id} (polling, later server-sent events)
    A-->>W: invoice + findings
```

Failure handling: if the enqueue fails after the DB insert, a **sweeper** re-enqueues documents stuck in `received`.
Messages that fail repeatedly go to a **poison queue** and the document is marked `failed` with a visible reason.

## 5. Where the LLM is used — and where it is NOT

| Task | LLM? | Why |
|---|---|---|
| Reading UBL / CII XML | **No** | Deterministic parsing is exact, testable and free |
| Reading ZUGFeRD | **No** (XML part) | The XML is the legally leading part (F15) |
| Validating format and business rules | **No** | Official KoSIT validator + our deterministic checks. Legal-facing |
| VAT maths, totals, duplicates, mandatory fields | **No** | Plain code with unit tests |
| Deciding "is this a valid e-invoice / is input VAT OK" | **No, never** | Not our role (no tax advice). The validator is not a legal prerequisite (F16) |
| Extracting fields from plain PDFs, scans, photos | **Yes** | No structured data exists. Output is schema-validated, checked, and uncertain fields go to human review |
| Explaining validator rule codes | **No for known codes** (curated DE/EN texts); **optional LLM fallback** for rare codes, using only the rule text, marked "AI-generated" | Explanations must be correct and reviewed |
| Writing SQL, changing data, calling tools | **No, never** | The LLM returns data only. Code decides what is stored |

**LLM safety rules:**
1. Invoice content is **untrusted input** (prompt injection is possible inside a PDF). The model has **no tools and
   no actions**. Its output must match a JSON schema and is then checked by code.
2. **Confidence comes from verification, not from the model's self-assessment.** A field is "uncertain" if it fails
   a check: format (IBAN checksum, VAT-ID pattern, dates), maths (net + VAT = gross per rate), presence (the
   extracted invoice number really appears in the PDF text layer), or plausibility (German VAT rates).
3. Only the document being processed is sent. Never other tenants' data, never user profile data.
4. EU processing only (Azure OpenAI Data Zone Standard EU, §11). Prompts are not used for training per Microsoft's
   data-privacy terms. Abuse-monitoring retention is a known caveat (§11).
5. One extraction interface with interchangeable providers: Azure OpenAI (M2), optional Document Intelligence
   baseline (M3), self-hosted vLLM (M7, OpenAI-compatible API). The M3 eval set compares them on equal terms.

## 6. Data model (sketch)

As built (M1, M2a, M2b): ORGANIZATION, USER, MEMBERSHIP, DOCUMENT, INVOICE, FINDING, FIELD_REVIEW and AUDIT_EVENT
with the fields shown here. Invoice lines and the VAT breakdown are part of the INVOICE's JSONB model, not tables
([ADR-0015](decisions/0015-store-results-as-summary-columns-plus-jsonb.md)). Exports are built on request and not
stored; an `export.created` audit event records them ([ADR-0017](decisions/0017-review-approval-and-export.md)).

```mermaid
erDiagram
    ORGANIZATION ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : has
    ORGANIZATION ||--o{ DOCUMENT : owns
    DOCUMENT ||--o| INVOICE : "is read as"
    DOCUMENT ||--o{ FINDING : has
    DOCUMENT ||--o{ FIELD_REVIEW : "corrected by"
    ORGANIZATION ||--o{ AUDIT_EVENT : logs

    ORGANIZATION {
        uuid id
        string name
        string vat_status "regular or kleinunternehmer (M2+)"
    }
    USER {
        uuid id
        string idp_tenant_id "token tid"
        string idp_object_id "token oid, no email or name"
    }
    MEMBERSHIP {
        uuid org_id
        uuid user_id
        string role "owner, member, accountant"
    }
    DOCUMENT {
        uuid id
        uuid org_id
        string sha256 "unique per org"
        string media_type "from content"
        int size_bytes
        string original_filename
        string blob_name "orgs/org/originals/sha256"
        string source "upload (M1), email (M6)"
        string status "received, processing, ready, needs_review, approved, failed"
        uuid uploaded_by
        datetime approved_at "and approved_by (M2b)"
    }
    INVOICE {
        uuid id
        uuid document_id "unique"
        string source "xml, zugferd or ai"
        string syntax "ubl-invoice, ubl-creditnote, cii"
        string specification_id "BT-24 profile"
        string number "BT-1"
        date issue_date "BT-2"
        string seller_name "BT-27"
        string seller_vat_id "BT-31"
        decimal gross_total "BT-112, also net, VAT, due"
        jsonb model "full invoice model incl. lines"
        string validation_outcome "accepted, rejected, no_scenario, not_processable"
        string validator_engine "and configuration"
        string pipeline_version
        string ai_model "and input/output tokens, seconds (ai only)"
    }
    FINDING {
        uuid id
        uuid document_id
        string origin "kosit or belegfluss"
        string code "e.g. BR-CO-15, BF-DUPLICATE"
        string severity "error, warning, info"
        string message "official rule text (kosit)"
        string business_terms "e.g. BT-112"
        jsonb params "values for the message"
    }
    FIELD_REVIEW {
        uuid id
        uuid document_id
        uuid org_id
        string field "e.g. due_date"
        string before
        string after
        uuid reviewed_by
        datetime at
    }
    AUDIT_EVENT {
        uuid id
        uuid org_id
        uuid actor_user_id
        string action "e.g. document.uploaded"
        uuid target_id
        datetime at
    }
```

Rules: every table that holds customer data has `org_id`. Every route that touches customer data is
`/orgs/{org_id}/…` and depends on one membership check; queries filter by `org_id` (and by `org_id` + `id` for a
single document). Cross-organisation access is tested ([ADR-0013](decisions/0013-tenancy-org-scoped-routes.md)). The
language choice is a browser cookie for now ([ADR-0010](decisions/0010-web-i18n-next-intl-without-url-locale.md)). PostgreSQL row-level security is considered as defence in depth in M9. The audit log is
append-only and holds **no invoice content**, only IDs and actions.

## 7. Security and GDPR boundaries

```mermaid
flowchart TB
    subgraph internet["Public internet (untrusted)"]
        browser["Browser"]
        files["Uploaded files<br/>(untrusted content)"]
    end
    idp["Entra External ID"]
    subgraph edge["Edge: HTTPS only"]
        ingress["Ingress / TLS<br/>(managed certs)"]
    end
    subgraph appzone["App zone (EU, North Europe)"]
        subgraph public["Reachable through ingress"]
            web["Web"]
            api["API<br/>authn + authz + org isolation"]
        end
        subgraph internal["No public ingress"]
            worker["Worker"]
            validator["Validator<br/>(has no auth)"]
        end
    end
    subgraph aizone["AI zone (EU Data Zone)"]
        aoai["Azure OpenAI"]
    end
    subgraph datazone["Data zone (EU), encrypted at rest"]
        pg[("PostgreSQL")]
        blob[("Blob + Queue")]
    end

    browser --> ingress
    files -- "upload" --> ingress
    browser -. "OIDC sign-in" .-> idp
    ingress --> web
    ingress --> api
    worker -- "internal network" --> validator
    worker -- "Managed Identity" --> aoai
    api -- "Managed Identity" --> datazone
    worker -- "Managed Identity" --> datazone
```

Every arrow into the data and AI zones uses Managed Identity (no keys).
- As built in M4a there is no secret at all: storage keys, database passwords, the registry admin user and the
  OpenAI keys are switched off. M5a adds telemetry without one: it signs in with Entra ID, and key ingestion is
  off. So there is no Key Vault yet; it comes with the first real secret (ADR-0025, expected in M6).
- **M6a adds two secrets, the first ones** (ADR-0030):
  - the automation key, between n8n and the API
  - Mailgun's webhook signing key, which the API checks
  - **How they're held:** in a Key Vault per environment (RBAC), read by Container Apps through the apps' managed
    identities. The values are written by the owner's script, never by Terraform or git.
  - **A key shorter than 24 characters counts as unset,** so a placeholder can never work.
- **n8n's webhook is public** (the mail service must reach it). Everything behind it is checked in the API:
  - the automation key (401)
  - Mailgun's HMAC signature and its age (403)
  - replay binding of the signature token to one email (403)
  - the hashed address (404)
  - daily caps (429)
  - type sniffing, size and dedupe, as for uploads

  n8n has no editor in the cloud and keeps no run data.
- **M6b sends email without a key** (ADR-0032): the API and the sweep job use the app's managed identity, with a
  custom role that can send but can't read or regenerate the Communication Service's access keys.
- **M6b's public links** (confirm, stop, the accountant's download) carry their token in the URL fragment (`#`),
  which browsers never send to the server. The page removes it from the address bar and POSTs it in the body to
  `/public/...`, so no token reaches a request log. Confirmation and download tokens are stored as SHA-256 only.
  Unknown, expired, used and revoked tokens all get the same 404. A download link lasts 14 days and ends at once when
  the accountant is turned off.
- The validator has internal ingress only. In Container Apps that means reachable inside the environment, not only
  by the worker.
  - M8 showed per-app rules on AKS: a NetworkPolicy, tried for real by the smoke test.
  - AKS was torn down (ADR-0037), so on Container Apps this stays an open point for M9's review.

| Concern | Control |
|---|---|
| Data residency | All resources in EU regions. **As built (M4a):** apps, documents and database in North Europe (Ireland), because Germany West Central refused PostgreSQL for this subscription (ADR-0021). Identities, state and Azure OpenAI in Germany West Central, OpenAI processing in the EU Data Zone. Entra External ID: EU (§11) |
| Authentication | Entra External ID (OIDC). API validates JWT signature, issuer, audience and expiry. No own password storage |
| Authorisation / tenant isolation | Membership check on every request; `org_id` required in the data-access layer; tests for cross-tenant access. **M9a:** a test reads every route from the OpenAPI schema and expects 404 for a non-member; **row-level security** in the database, forced on the owner and failing closed ([ADR-0038](decisions/0038-row-level-security-fail-closed.md)) |
| Secrets | **As built (M4a): none exist.** Managed Identity for DB (Entra token as password), Blob, Queue, the queue scaler, image pulls and OpenAI; GitHub Actions via OIDC. Telemetry needs no secret either: it signs in with Entra ID (M5a, ADR-0025). **M6a:** Key Vault (RBAC) holds the automation key and Mailgun's signing key, read with managed identity; the values come from the owner's script, never Terraform or git. Nothing in git (`.env` and `*.tfvars` ignored). Secret scanning in CI |
| Untrusted files | Size/type limits; parse XML with a hardened parser (no external entities, no network); PDFs processed in the worker only; rendered invoice HTML is sandboxed (CSP, sandboxed iframe) because a JS-injection bug was found via attachment file names in the official visualisation (einvoicing §4.6) |
| Validator | Never reachable from outside, because it has no authentication (F36). M4a: internal ingress, checked by the smoke test on every deploy. M8 (AKS rehearsal): a NetworkPolicy so only the worker reaches it, checked for real by `smoke-aks.sh`; torn down with the cluster |
| Logging and telemetry | Structured logs with an allowlist of fields. **No invoice content, names, IBANs or file names** in logs or traces. **M5a:** Belegfluss adds only IDs, categories and AI token counts to spans, and never exception messages (types only). Library spans record URL paths, query strings (only the export's date range), SQL with placeholders, and HTTP status codes; no bodies and no headers. Checked by `tests/test_telemetry.py` with a marked document. Not traced: health checks and the worker's empty queue polls. FastAPI's own built-in telemetry is off (its logs include exception messages). Every remaining trace is kept (fixed-percentage sampler at 100 %; the daily log cap bounds the cost). Remaining risk: a library error message quoting a value (ADR-0025) |
| Deletion & export (GDPR Art. 15/17/20) | **As built (M5b, ADR-0027):** Settings → Your data. **Export** (`GET /me/export`): a ZIP of every original, `data.json` (everything stored about the user and their organisations) and an explanation in German and English; up to 500 documents or 200 MB. **Delete my account** (`DELETE /me`, confirmed by a typed word): one transaction deletes every organisation where the user is the only member (the database cascades to everything in it), the user and their memberships, and writes `user.deleted` with IDs only. Then the blobs `orgs/<org_id>/` are deleted. **Delete one document** (M5c, ADR-0028, `DELETE /orgs/{org_id}/documents/{document_id}`, on the document's page): the file first, then the rows (cascade), audited with IDs; a failed file deletion deletes nothing (503), because the sweep doesn't look inside live organisations. The sweep removes leftover blob folders of deleted organisations, at most 10 per run. The sign-in account in the External ID tenant is deleted by the owner's script (`signin_deletions`, within 30 days). After deletion, data remains up to 7 days in backups and blob soft delete. Users are told that **they** must keep invoices 8 years (F18): Belegfluss is not their archive |
| Encryption | TLS in transit (storage minimum TLS 1.2; PostgreSQL `require_secure_transport = on`). At rest with Microsoft-managed keys: storage `keySource = Microsoft.Storage`, PostgreSQL `dataEncryption = SystemManaged` (read back 2026-11-26) |
| Processor role and consent | For pilot businesses, Belegfluss processes their business partners' data as a **processor**. **As built (M5b):** the AVV with the technical and organisational measures is an annex of the terms, accepted electronically (Art. 28 (9)). Organisation routes answer `403 terms.required` until the current version (`legal.TERMS_VERSION`) is accepted; `/me` routes (export, delete) never need it. The research consent is optional and unticked, and revocable in Settings; grants and withdrawals are in the audit log. Legal texts: `apps/web/src/legal/`, the Impressum at runtime from GitHub secrets ([docs/legal/](legal/README.md)). No browser telemetry, so no cookie banner (§ 25 (2) no. 2 TDDDG) |
| Supply chain | Pinned dependencies and base-image digests, Dependabot. **M4a:** every release image is scanned by Trivy (fails on fixable HIGH/CRITICAL) with a CycloneDX SBOM; the third-party n8n image (M6a) is scanned report-only and fixed by n8n updates (ADR-0030); runtime images have no package managers; tools in CI are pinned binaries with checked SHA-256 |

## 8. Deployment views

### 8.1 M1–M3: local (Docker Compose)

```mermaid
flowchart LR
    subgraph compose["docker compose (developer laptop / CI)"]
        web["web :3000"]
        api["api :8000"]
        worker["worker"]
        validator["validator :8080<br/>(not published to host in CI)"]
        pg[("postgres :5432")]
        azurite[("azurite<br/>blob + queue")]
    end
    web --> api --> pg
    api --> azurite
    worker --> azurite
    worker --> pg
    worker --> validator
```

Sign-in uses the real (free) Entra External ID dev tenant. Automated tests use locally signed test tokens, so CI
needs no internet login.

As built (M2a): `postgres`, `azurite`, `api`, `worker`, `validator` and `web`. Published ports are bound to 127.0.0.1;
the validator has no published port (reachable by the worker only, checked in CI).

As built (M2b), for live AI runs only: `compose.ai.yaml` stops the Compose worker and publishes the validator on
127.0.0.1:8081. The worker then runs on the host (`scripts/run-ai-worker.ps1`), signs in to Azure OpenAI with the
developer's `az login` (keyless) and calls the dev deployment (gpt-5.4-mini, Data Zone Standard EU, Germany West
Central, keys switched off). The default stack and CI make no AI calls ([setup](setup/azure-openai-dev.md)).

### 8.2 M4–M7: Azure Container Apps (Terraform)

```mermaid
flowchart TB
    subgraph rg["Resource group per environment (dev, prod), North Europe"]
        subgraph cae["Container Apps environment (Consumption profile)"]
            web["web<br/>external ingress, min 0<br/>app.invoklar.de (M10b)"]
            api["api<br/>external ingress, min 0"]
            worker["worker<br/>no ingress, KEDA queue rule, min 0"]
            validator["validator<br/>internal ingress, min 0"]
            jobs["jobs: migrate, sweep"]
            automation["automation (n8n, M6a)<br/>external ingress, min 0"]
        end
        kv["Key Vault, RBAC (M6a)"]
        acs["Communication Service + Email service<br/>data location Europe (M6b)<br/>sender domain mail.invoklar.de (M10b)"]
        st[("Storage account<br/>blob + queue, keys off")]
        logs["Log Analytics<br/>daily cap"]
        appi["Application Insights<br/>key ingestion off (M5a)"]
        alerts["4 metric alerts + workbook"]
    end
    subgraph shared["rg-belegfluss-shared (both environments)"]
        pg[("PostgreSQL 18 B1ms<br/>Entra only, one DB per env")]
        acr["Container registry"]
        ids["App identities"]
        ag["Action group<br/>email to the owner"]
    end
    aoai["Azure OpenAI<br/>Data Zone Standard EU"]
    gh["GitHub Actions<br/>(OIDC federation, no secrets)"]
    gh -- "terraform apply, image push, deploy" --> rg
    gh -- "push images" --> acr
    gh -. "uptime probe every 6 h" .-> cae
    cae --> pg
    worker --> aoai
    automation -. "secret references" .-> kv
    api -- "send (managed identity)" --> acs
    jobs -- "notes, monthly links" --> acs
    cae -- "OpenTelemetry, Entra token" --> appi
    appi --> logs
    alerts --> ag
```

**As built (M4a, dev):**
- **Terraform:** three stacks (ADR-0020): `infra/bootstrap` and `infra/shared` applied by the owner,
  `infra/environment` by the pipeline.
- **Shared, in `rg-belegfluss-shared`:**
  - registry (Standard, free in year one, admin off)
  - **one** PostgreSQL 18 B1ms server (free in year one, Entra-only) with a database per environment
  - the app identities
- **Per environment, in `rg-belegfluss-dev`:**
  - Log Analytics with a daily cap
  - the Container Apps environment (built-in Consumption profile)
  - storage with shared keys off
  - `web`, `api` (external), `validator` (internal), `worker` (KEDA queue rule using the app identity), all at
    zero replicas when idle
  - the `migrate` job (started by the pipeline) and the `sweep` job (every 15 minutes)
- **Region:** North Europe, see ADR-0021.
- **Added in M6:** the `automation` app and a Key Vault (M6a, ADR-0030); the Communication Service with its Email
  service and Azure-managed domain, in data location Europe (M6b, ADR-0032). Sending is switched on per environment
  by the GitHub variable `EMAIL_OUT_ENABLED` (dev: on; prod: on since M10b).
- **Added in M10b (prod, [runbook](runbooks/launch-domain.md)):** the domain `invoklar.de`, its DNS at the
  registrar (INWX), one subdomain per service so their records never collide:
  - `app.invoklar.de`: a custom hostname on `web` with a free managed certificate
  - `mail.invoklar.de`: a customer-managed ACS email domain (SPF, DKIM, DKIM2 verified), sender
    `noreply@mail.invoklar.de` shown as "Invoklar"
  - `in.invoklar.de`: MX records to Mailgun's EU region, one route that forwards to n8n and stores nothing
  - `_dmarc`: a report-only DMARC policy (`v=DMARC1; p=none`) for the whole domain (2026-12-15)
  - dev keeps the Azure-managed sender and default addresses
- **Releases:** `.github/workflows/deploy.yml` (ADR-0022).
- **Cold starts:** measured in [M4a.md](milestones/M4a.md).

**Monitoring (M5a, [ADR-0025](decisions/0025-telemetry-opentelemetry-keyless-no-key-vault-yet.md)):**
- **Application Insights per environment:** workspace-based, in the environment's Log Analytics workspace, so it
  shares the daily cap. Key (local) ingestion is off.
- **Who sends:** the API, the worker and the sweep job, through the Microsoft OpenTelemetry Distro. They sign in
  with the app identity, which has "Monitoring Metrics Publisher" on that resource only.
- **Traces:**
  - One trace follows a document from the upload request through the queue (W3C `traceparent` in the message) to
    the worker's "process document" span.
  - The worker span contains the validator, Azure OpenAI, storage and database calls.
- **4 metric alerts:** failed requests and jobs, failed dependencies, exceptions, and error logs. They email the
  owner through `ag-belegfluss-owner` in the shared resource group. Its email address must be verified with a
  one-time code, or nothing is delivered (setup guide, step 3). Runbook: [alerts.md](runbooks/alerts.md).
- **Dashboard:** the workbook "Belegfluss \<env\>" (`infra/environment/workbook.json`).
- **Uptime:** `.github/workflows/uptime.yml` calls web and API every 6 hours from GitHub. Incidents go in
  [docs/incidents/](incidents/).

### 8.3 M8: AKS (Helm), a rehearsal, torn down again

**As built** ([ADR-0036](decisions/0036-aks-rehearsal-next-to-dev.md), [M8.md](milestones/M8.md)):
- **The runtime:** a rehearsal next to dev, with dev's images, settings, database, storage, queue and app identity.
  - The cluster ran in **Sweden Central**: North Europe allowed no VM size for this subscription. The data stayed in
    North Europe.
  - **Torn down** after the measurements ([ADR-0037](decisions/0037-aks-torn-down-container-apps-stay.md)); dev and
    prod stay on Container Apps.
  - Everything rebuilds from git ([runbook](runbooks/aks.md)).

```mermaid
flowchart LR
  user[Browser / k6] -->|"HTTPS (Let's Encrypt)"| gw[Envoy Gateway<br/>reserved IP]
  gw -->|"/api (weights: stable / canary)"| api[api ×2..4<br/>HPA, PDB]
  gw -->|"/"| web[web ×2..4<br/>HPA, PDB]
  worker[worker 0..3<br/>KEDA ScaledObject] -->|NetworkPolicy: only the worker| val[validator<br/>ClusterIP]
  keda[KEDA add-on<br/>own identity, read-only] -.->|queue length| q[(Queue, North Europe)]
  api -->|workload identity| data[(PostgreSQL, Blob, Queue,<br/>OpenAI, App Insights)]
  worker -->|workload identity| data
  q --> worker
```

- **Cluster** (`infra/aks`): free tier, one `Standard_D4as_v6` node (autoscaler up to 2), Azure CNI overlay with
  Cilium, Entra-only access, the KEDA add-on.
- **Platform** (`scripts/aks/platform.sh`): Envoy Gateway (Gateway API), cert-manager, and a namespace with Pod
  Security `restricted`.
- **App** (`deploy/helm/belegfluss`): one chart, with NetworkPolicies (default deny; the gateway may reach web and
  api; only the worker may reach the validator).
- **Pipeline** (`aks.yml`): OIDC as dev's deploy identity; the values come from dev's Container Apps; the Impressum
  from GitHub secrets.

## 9. Repository layout (monorepo)

Folders are created **when the milestone needs them**, not up front ([ADR-0002](decisions/0002-plain-monorepo-layout.md)).

```text
belegfluss/
├── apps/
│   ├── web/                 # Next.js + TypeScript (M1)
│   └── api/                 # Python package "belegfluss": API + worker entrypoints (M1/M2)
├── services/
│   └── validator/           # Dockerfile + pinned official KoSIT config, no own code (M2)
├── infra/                 # Terraform: bootstrap/, shared/, environment/ (M4, ADR-0020)
├── deploy/helm/             # charts (M8)
├── automation/n8n/          # exported workflows (M6)
├── eval/                    # labelled-set manifest, eval runner, reports (M3)
├── finetune/                # fine-tuning scripts, config and Kaggle jobs (M7)
├── scripts/                 # e.g. fetch-test-data (pinned, checksummed) (M2)
├── docs/                    # this documentation
└── .github/workflows/       # CI/CD (M1)
```

## 10. Key decisions and options

Each row is detailed in an ADR. ✅ = recommended.

### 10.1 Monorepo layout → [ADR-0002](decisions/0002-plain-monorepo-layout.md)

| Option | Pros | Cons |
|---|---|---|
| ✅ Plain-folder monorepo, native tools (uv for Python, pnpm for web) | One PR per milestone covers web + API + infra; no extra tooling to learn or explain | No build caching across apps (not needed at this size) |
| Monorepo with Nx / Turborepo | Task caching, dependency graph | Extra complexity mainly for JS; little value for Python |
| Polyrepo (web, api, infra separately) | Clear boundaries | Cross-repo changes and versioning overhead for one developer |

### 10.2 Authentication → [ADR-0003](decisions/0003-auth-entra-external-id.md)

| Option | Pros | Cons |
|---|---|---|
| ✅ Microsoft Entra External ID | Azure-native CIAM; first 50,000 MAU free; email+password, one-time passcode, Google, Apple, custom OIDC; no password storage on our side; MSAL for the SPA, standard JWT validation in FastAPI | Vendor-specific setup; local dev needs internet. EU data location confirmed for our tenant (M1) |
| Azure AD B2C | Mature | **Not sold to new customers since 1 May 2025** |
| Own auth (fastapi-users or Auth.js + email magic links) | Full control, works offline | We store credentials or tokens and own the security risk; doesn't build Azure identity experience |
| Keycloak (self-hosted) | Open source, EU hosting under our control | One more stateful service to run, patch and back up |
| Auth0 / Clerk | Very easy | US vendors, extra GDPR assessment, cost at scale |

### 10.3 Background jobs → [ADR-0004](decisions/0004-jobs-storage-queue-with-db-status.md)

| Option | Pros | Cons |
|---|---|---|
| FastAPI BackgroundTasks | Zero infrastructure | Jobs are lost on restart; no retries; can't scale the worker separately |
| PostgreSQL as queue (`SKIP LOCKED`, e.g. procrastinate) | Transactional with the data (no dual write); one less service | Scaling the worker to zero needs a custom KEDA scaler; polling load on the DB |
| ✅ Azure Storage Queue (Azurite locally) + DB status as source of truth | Very cheap; native KEDA `azure-queue` scale rule in Container Apps and AKS (scale to zero); same code locally and in Azure | Dual write (DB + queue), handled by an idempotent worker + sweeper; max 64 KB messages (we only send IDs) |
| Azure Service Bus | Sessions, dead-lettering, topics | More than we need; Basic tier has no topics |
| Celery + Redis | Popular | Redis to operate; not Azure-native |

### 10.4 Running the Java validator → [ADR-0005](decisions/0005-validator-as-internal-daemon.md)

Options A–D are compared in [einvoicing.md §4.4](research/einvoicing.md#44-how-belegfluss-can-call-the-validator-from-python).
✅ **Daemon mode in its own internal-only container**, configuration pinned by version, several configurations side
by side when XRechnung 4.0 arrives. Verified by running it: 200 / 406 / 422 behaviour as documented (F35).

### 10.5 Processing and the LLM boundary → [ADR-0006](decisions/0006-deterministic-first-llm-boundary.md)

| Option | Pros | Cons |
|---|---|---|
| ✅ Deterministic first; LLM only for unstructured documents; verification-based confidence; human review | Exact where data exists; explainable; cheap | Two paths to maintain (XML and LLM) |
| LLM for everything (also XML) | One path | Wrong for legal data, costly, non-deterministic, ignores the leading XML (F15) |
| OCR + templates/rules only | No LLM cost | Brittle across layouts; weak for photos |
| Azure Document Intelligence prebuilt-invoice | Purpose-built, German supported | Field set fixed; cost; less learning value. Kept as an **eval baseline** in M3 |

### 10.6 Hosting path: Container Apps vs AKS → [ADR-0007](decisions/0007-container-apps-first-aks-later.md)

| Option | Pros | Cons |
|---|---|---|
| ✅ Container Apps in M4, migrate to AKS in M8 (time-boxed) | Cheapest way to be live early (scale to zero, free monthly grant); AKS skills are added later on a working system; a real migration story | Two runtimes to learn; Helm charts written in M8 |
| AKS from M4 | Kubernetes from day one | Always-on node cost; slower to first production; more ops before any user |
| App Service | Simple PaaS | Weak fit for queue workers and the validator sidecar; no Kubernetes story |

### 10.7 Test data → [ADR-0008](decisions/0008-test-data-sourcing-and-licensing.md)

✅ Fetch pinned official suites by script with SHA-256 (not vendored); generate our own ZUGFeRD and synthetic
invoices; never commit FeRD samples (no redistribution licence, F44); build a labelled PDF set from official XML
(ground truth) for M3.

### 10.8 Accountant export → [ADR-0009](decisions/0009-accountant-export-zip-and-csv-first.md)

✅ ZIP of originals + CSV summary first. DATEV-Format (EXTF) only if accountants ask, because it needs their account
numbers and Berater/Mandant numbers (F46). DATEV APIs not before real demand.

### 10.9 Smaller choices (decided in their milestone, listed here so nothing is hidden)

| Topic | Options | Current leaning | Decide in |
|---|---|---|---|
| i18n in Next.js | next-intl · i18next · built-in routing only | **Decided:** next-intl without locale in the URL | [ADR-0010](decisions/0010-web-i18n-next-intl-without-url-locale.md) |
| Typed API client | openapi-typescript + openapi-fetch · orval · hand-written | **Decided:** openapi-typescript + openapi-fetch, CI drift check | [ADR-0011](decisions/0011-typed-api-contract-openapi.md) |
| XML parsing | own lxml mapping for UBL and CII · official KoSIT visualisation step-1 XSLT (UBL/CII → one semantic model) via Saxon | **Decided:** official transform via saxonche (spike: 86/86 files, 0 mismatches) | [ADR-0014](decisions/0014-read-xml-with-official-kosit-transform.md) |
| Live updates in UI | polling · server-sent events · WebSockets | **Built (M2a):** polling every 2 s while documents are processing; SSE later if needed | M2a |
| Container registry | Azure Container Registry · GitHub Container Registry | **Decided:** ACR Standard (free for 12 months), pulls with the app identity; Basic or GHCR after the free year | [ADR-0021](decisions/0021-keyless-runtime-shared-free-tier-database.md) |
| Terraform state | Azure Storage backend · Terraform Cloud | **Decided:** Azure Storage, Entra auth, one container per stack, versioning | [ADR-0020](decisions/0020-terraform-layout-state-and-who-applies.md) |
| Email ingestion (M6) | mailbox OAuth · shared free mailbox · `.eml` upload · secret forwarding address at an inbound-email provider | **Decided:** a secret, hashed, rotatable address per organisation; Mailgun EU → n8n → API. n8n's licence FAQ allows "behind the scenes" use that users trigger (checked 2026-12-07); ask license@n8n.io before charging | [ADR-0030](decisions/0030-n8n-headless-workflows-from-git-key-vault.md), [ADR-0031](decisions/0031-inbound-email-forwarding-address.md) |
| Email out (M6b) | n8n sends · Mailgun sends · the API sends with Azure Communication Services; ZIP attachments · an expiring link | **Decided (owner):** the API sends with ACS, keyless; the accountant gets a monthly link (14 days), the ZIP built at download time. The Azure-managed sender until the domain was bound (prod: `mail.invoklar.de` since M10b) | [ADR-0032](decisions/0032-email-out-azure-communication-services.md) |
| Fine-tuned model (M7) | Qwen3-VL-2B or 4B, Qwen3.5, Gemma; LoRA; served with vLLM | **Decided:** Qwen3-VL-2B + LoRA, trained on Kaggle, public on Hugging Face; ties `gpt-5.4-mini` on new layouts, 4.5× slower, dearer: **not in prod** | [ADR-0033](decisions/0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md), [ADR-0035](decisions/0035-open-model-not-in-prod.md) |

### 10.10 AI extraction → [ADR-0016](decisions/0016-ai-extraction-azure-openai-verified-by-code.md) (M2b)

| Option | For | Against |
|---|---|---|
| ✅ Azure OpenAI gpt-5.4-mini, Data Zone Standard EU, page images + text layer, structured outputs, keyless, verified by code | Reads photos and scans; values checked by arithmetic, formats and presence in the text layer; no key to leak | Costs per token (measured $0.0043 per document); model retires 2027-09-21 |
| gpt-5-mini (the plan) | About 2.5× cheaper per token | **0 EU Data Zone quota** in this subscription (checked 2026-11-24) |
| Document Intelligence `prebuilt-invoice` | Purpose-built | Fixed field set, $10 per 1,000 pages: **M3 baseline** |
| Global Standard deployment | Quota available, cheaper | May process outside the EU |

### 10.11 Review, approval and export → [ADR-0017](decisions/0017-review-approval-and-export.md) (M2b)

✅ Corrections only for AI-read invoices (the XML is legally leading), each stored as before/after in `field_reviews`.
Approval with open errors needs an explicit, audited acknowledgement. The export contains approved documents only,
originals byte-identical, plus a German-Excel CSV; it is built on request and not stored.

### 10.12 Evaluation and the CI gate → [ADR-0018](decisions/0018-evaluation-dataset-metrics-and-gate.md) (M3)

```mermaid
flowchart LR
    S["KoSIT suite XML<br/>+ synthetic generator"] --> R["render: official PDF view (FOP),<br/>HTML templates (Chromium),<br/>photos and scans"]
    R --> M[("manifest: labels + SHA-256<br/>(committed)")]
    R --> Z[("eval-dataset-v1.zip<br/>(private release)")]
    Z --> L["live run (local or eval-live)<br/>Azure OpenAI / Document Intelligence"]
    L --> C[("recordings + report<br/>(committed)")]
    C --> G["CI gate on every PR:<br/>replay with current code,<br/>compare with baseline.json"]
    M --> G
```

✅ Official renders + synthetic layouts + photo/scan variants (206 documents, split by source into dev 79 / test 127);
strict field metrics with confidence intervals; the PR gate replays recorded answers (free, no secrets) and
requires a new live run when the prompt fingerprint or the dataset changes. Live runs from GitHub sign in with OIDC
and a user-assigned managed identity that trusts only the `eval` environment on `main`
([ADR-0019](decisions/0019-ci-to-azure-with-oidc-managed-identity.md)).

## 11. Azure facts checked in M0

| Fact | Source | Status |
|---|---|---|
| Entra External ID is Microsoft's CIAM solution; Azure AD B2C not sold to new customers since 1 May 2025 | [External ID overview](https://learn.microsoft.com/en-us/entra/external-id/customers/overview-customers-ciam), [B2C overview](https://learn.microsoft.com/en-us/azure/active-directory-b2c/overview) | ✅ |
| External ID: first 50,000 MAU free | [pricing](https://azure.microsoft.com/en-us/pricing/details/microsoft-entra-external-id/) | ✅ |
| External tenant country/region is chosen at creation and can't be changed; Entra stores most data in the EU Data Boundary for EU tenants, but **external tenant locations "may differ"** | [create external tenant](https://learn.microsoft.com/en-us/entra/external-id/customers/how-to-create-external-tenant-portal), [data residency](https://learn.microsoft.com/en-us/entra/fundamentals/data-residency), [EU storage](https://learn.microsoft.com/en-us/entra/fundamentals/data-storage-eu) | ✅ confirmed for our tenant on 2026-11-24: Germany, "EU Model Clause compliant datacenters", `tenant_region_scope: EU` |
| Container Apps scale to zero (no usage charges at zero); event-driven jobs and `azure-queue` scaler | [scaling](https://learn.microsoft.com/en-us/azure/container-apps/scale-app), [jobs](https://learn.microsoft.com/en-us/azure/container-apps/jobs) | ✅ |
| Container Apps free grant per subscription/month: 180,000 vCPU-s, 360,000 GiB-s, 2M requests | [pricing](https://azure.microsoft.com/en-us/pricing/details/container-apps/) | ✅ |
| Azure OpenAI "Data Zone Standard" processes data only within the EU data zone | [deployment types](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types) | ✅ |
| Which GPT models are available as Data Zone Standard EU and in which regions | [region availability](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability) (updated 2026-10-19) | ✅ 2026-11-24: gpt-5-mini, gpt-4.1-mini, gpt-5-nano, gpt-5.4-mini in Germany West Central and Sweden Central (among others) |
| **Offered ≠ usable:** quota is per subscription and region. This subscription (pay-as-you-go) had 0 Data Zone Standard quota for gpt-5-mini in 7 EU regions, but 200 for gpt-5.4-mini in Germany West Central | `az cognitiveservices usage list` (2026-11-24) | ✅ checked in M2b |
| Entra ID sign-in to Azure OpenAI needs a custom subdomain, which can't be changed later; key access can be switched off (`disableLocalAuth`) | [custom subdomains](https://learn.microsoft.com/en-us/azure/ai-services/cognitive-services-custom-subdomains), [disable local auth](https://learn.microsoft.com/en-us/azure/ai-services/disable-local-auth) | ✅ checked in M2b (read back on the dev resource) |
| Prompts/completions not used to train foundation models; abuse monitoring may store data (EEA reviewers for EEA deployments) | [data privacy](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy) | ✅ |
| PostgreSQL Flexible Server smallest Burstable is B1ms; Burstable "not recommended for production" | [compute options](https://learn.microsoft.com/en-us/azure/postgresql/flexible-server/concepts-compute-storage) | ✅ (price ❌) |
| Document Intelligence `prebuilt-invoice` exists and supports German | [invoice model](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/invoice), [languages](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/language-support/prebuilt) | ✅ (price ❌) |
| Storage Queue messages ≤ 64 KB; Service Bus Basic has no topics | [queue pricing](https://azure.microsoft.com/en-us/pricing/details/storage/queues/), [Service Bus pricing](https://azure.microsoft.com/en-us/pricing/details/service-bus/) | ✅ |
| n8n Sustainable Use License terms | [LICENSE.md](https://github.com/n8n-io/n8n/blob/master/LICENSE.md) | ✅ (interpretation ⚠️) |
| AKS has a Free control-plane tier (dev/test, < 10 nodes recommended, no uptime SLA); nodes are paid | [AKS pricing tiers](https://learn.microsoft.com/en-us/azure/aks/free-standard-pricing-tiers) | ✅ |
| Container Apps offer free managed certificates for custom domains, **but the app must be publicly reachable and running during issuance and renewal**, which affects scale-to-zero for the web app | [custom domains + managed certificates](https://learn.microsoft.com/en-us/azure/container-apps/custom-domains-managed-certificates) | ✅ (caveat for M4) |
| Azurite emulates Blob, Queue and Table (Table in preview) locally | [Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite) | ✅ |
| vLLM provides an OpenAI-compatible server (chat completions, `vllm serve`) | [vLLM docs](https://docs.vllm.ai/en/stable/getting_started/quickstart/) | ✅ M7: vLLM 0.34.0 served Qwen3-VL-2B (images + JSON schema) on a T4 ([spike](../eval/reports/m7/spike.md)) |

Prices did not render on the Azure pricing pages. **Every cost is estimated with the Azure pricing calculator and
recorded in [COSTS.md](COSTS.md) before deploying (M4).**

## 12. What this architecture deliberately does not do (yet)

- No microservices beyond what has a clear reason (the validator is separate because it is Java and unauthenticated;
  the worker is separate because it scales differently).
- No event sourcing, no CQRS, no service mesh.
- No GoBD-certified archive. Users keep their originals (F18, F19).
- No sending of invoices, no Peppol access point (possible future option, not in scope).
