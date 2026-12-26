# Project log

A dated diary: what was done, why, what was learned, what broke. Newest entry at the bottom.

---

## 2026-11-23 — Session 1: M0 research & design

**Done**
- Verified the German e-invoicing rules, formats, validator, test data and accountant export options against
  official sources. Wrote `docs/research/einvoicing.md` (49 facts with sources and status, open questions).
- Ran the official KoSIT validator v1.6.3 with the XRechnung configuration 2026-08-31 (CLI and daemon) on official
  test files plus two modified copies, in an `eclipse-temurin:21-jre` container. Output saved as
  `docs/research/evidence/validator-smoke-2026-11-23.txt`.
- Wrote the user interview guide (DE/EN), `docs/ARCHITECTURE.md` (8 diagrams), ADRs 0001–0009 (Proposed),
  `PLAN.md`, README draft, `COSTS.md`, M0 milestone notes with claims audit.
- Created the private GitHub repo, branch `m0-research`, PR for review.

**Why**
- To build on verified facts, not assumptions, and to agree on the architecture before any code exists.

**Learned**
- Since 2025 the **XML is the leading part** of a hybrid ZUGFeRD invoice. The PDF image no longer wins (BMF FAQ
  Q12a). A PDF-vs-XML consistency check is therefore a meaningful feature.
- Validation is **not** a legal prerequisite for input VAT (BMF FAQ Q7), so the app must phrase findings as hints.
- A **free official viewer** (ELSTER) exists, and DATEV Unternehmen online handles e-invoices. Viewing alone is not a
  product, and the interviews must test whether the workflow pain is real.
- The official validator configuration also covers **plain EN 16931** invoices. "Schematron N" can still be
  "ACCEPTABLE": information/warning messages don't reject.
- The JVM picked a ~1.9 GB default heap in the container, so `-Xmx` must be set later.
- FeRD's ZUGFeRD sample invoices have **no redistribution licence**. They must never be committed.

**What broke / workarounds**
- `bundesfinanzministerium.de` returned HTTP 503 to automated fetching. The pages loaded in a normal browser
  (Chrome), so the official FAQ and the letter landing pages were read there. The letter PDFs' text could not be
  extracted in the browser: loading a PDF library into the page was blocked by the tool permission system, and that
  approach was dropped. The FAQ (as of 29 Oct 2026) summarises the letters. Reading the PDFs is an open task before
  the pilot.
- DATEV's developer portal only renders with JavaScript. Read in Chrome. A cookie banner was left untouched.
- EUR-Lex returned an empty body. ViDA facts are marked as a caveat (search summary of the Commission page).
- Link check: Python's `urllib` reported false failures for some sites. `curl` confirmed HTTP 200. Lesson: verify
  link-check failures with a second client.
- Mermaid: a `;` inside a sequence-diagram message is a statement separator and broke rendering. Found by rendering
  all diagrams with mermaid-cli.

**Decisions**
- ADRs 0001–0009 proposed (see `docs/decisions/README.md`).
- Local AI-assistant instructions are kept out of git (`.gitignore`).

**Next**
- Review and approve the M0 PR; answer the open questions; start interviews; then M1 (local foundation).

---

## 2026-11-23 — M0 review outcome

**Decisions by the project owner**
- **M0 approved.** ADRs 0001–0009 are now *Accepted*. ADR-0003 is still conditional on the Entra External ID data
  location, which is checked in M1.
- **Proposal P1 (deploy right after M2) declined.** Azure deployment (M4) happens only after the full workflow is
  built and evaluated (M1–M3). The roadmap order is unchanged.
- **P2 (interviews during M1) and P3 (PDF-vs-XML check as a headline feature) adopted.**
- **Cost policy:** free tiers first. Paid services (e.g. Azure OpenAI, a larger model where accuracy needs it) are
  fine where they add value. Estimates go into `docs/COSTS.md` and are shared before anything paid is created.

**Next**
- Merge PR #1, then plan M1 (local foundation).

---

## 2026-11-23 — M1 planning and Phase A (local foundation, no Azure needed)

**Decisions in planning (owner)**
- Sign-in tenant through a normal Azure account (free sign-up, €0 in M1, budget alert right after creation),
  not the 30-day trial.
- Sign-in method: email one-time code (no passwords).

**Done**
- `docs/setup/entra-external-id.md`: step-by-step guide for the owner (Azure account → budget alert → external
  tenant → API + SPA registrations → email-OTP user flow). No client secrets anywhere.
- API (`apps/api`), Python 3.14 / FastAPI 0.165:
  - token validation (signature, issuer, audience, expiry, scope; `tid`+`oid`), with no bypass in app code
  - personal organisation on first sign-in; org-scoped routes, where non-members get 404
  - upload with size limit, type detection from content, SHA-256, unchanged originals in Blob, per-org duplicate
    detection, audit events without file names
  - SQLAlchemy 2.1 + Alembic on PostgreSQL 18
  - **63 tests** against real PostgreSQL and Azurite (testcontainers)
- Web (`apps/web`), Next.js 16.4 / React 19.3:
  - next-intl DE/EN without locale in the URL
  - MSAL React sign-in with runtime configuration (one image for all environments)
  - typed client generated from OpenAPI
  - inbox with upload and list
  - **25 Vitest + 5 Playwright tests**
- Docker Compose stack (Postgres, Azurite, API, web). Verified: all healthy, migrations on start, DE/EN, blob
  write/read.
- CI workflows: API, web, compose smoke test, gitleaks (binary pinned by checksum), Dependabot; actions pinned by
  commit SHA.
- ADRs 0010–0013 proposed (i18n, API contract, persistence, tenancy).

**Learned / changed from the plan**
- **TypeScript 5.9 instead of the planned 6.0.3.** openapi-typescript declares a peer dependency on TypeScript 5,
  and the official Next.js 16.4 scaffold uses `^5`. typescript-eslint doesn't support TypeScript 7 yet either.
- **ESLint stays on 9** (deprecated warning): eslint-plugin-react, -import and -jsx-a11y don't support ESLint 10
  yet.
- pnpm 12 blocks install scripts by default. `@parcel/watcher` and `@swc/core` (pulled in by next-intl's unused
  extraction tooling) ship prebuilt binaries, so their scripts are denied in `pnpm-workspace.yaml`.
- Next.js 16 "Cache Components" is opt-in and left off. Next.js says it becomes the default in the next major
  version, so that's a planned migration.
- MSAL React 5 calls `initialize()` and `handleRedirectPromise()` itself (read in its source). Our provider only
  creates the client after hydration, using `useSyncExternalStore`, which satisfies the React Compiler lint rules
  without suppressions.
- `UseDevelopmentStorage=true` points to `127.0.0.1` only (read in the Azure SDK source). Docker Compose uses a
  dedicated Azurite dev account instead, with a fake key marked inline for gitleaks.
- Starlette's test client now prefers `httpx2`; testcontainers moved modules to `testcontainers.community.*`. Both
  were switched, so the test run is warning-free.

**What broke**
- A `sed` edit put a real line break into a Python string, and a chained command committed it although the export
  had failed. Fixed in the next commit and verified (ruff, mypy, 63 tests). Lesson: use `set -e` when chaining
  checks and commits.
- First web test run: the placeholder check matched words inside ICU plural branches. The test regex was fixed.

**Next**
- CI results on draft PR #2 → Phase B once the owner has created the tenant → M1 docs and claims audit.

## 2026-11-24 — M1 Phase B1: Azure subscription and sign-in tenant

**Done**
- Subscription question: Azure for Students vs pay-as-you-go. Chose **pay-as-you-go**. Student subscriptions only
  allow a few regions by policy (Europe usually restricted), the offer is meant for education, Cost Management
  lists it as unsupported, and it is disabled when the credit or the 12 months run out. Reasons and sources added
  to `docs/setup/entra-external-id.md`.
- Owner created the subscription (Azure Plan, active, €0), a **€10/month budget** (alerts: actual 50 %, actual
  100 %, forecast 100 %, by email) and the external tenant **Belegfluss Dev** (`belegflussdev`).
- Read-only check in the portal: tenant country **Germany**, data location **"EU Model Clause compliant
  datacenters"**; the public discovery document reports `tenant_region_scope: EU`. Tenant resource in
  `rg-belegfluss-identity`, location Europe.
- Steps 4–6 redone in the external tenant (with the owner's approval, in the owner's browser): `belegfluss-api`
  (scope `access_as_user`, Admins only; `requestedAccessTokenVersion` was already 2), `belegfluss-web` (SPA,
  redirect `http://localhost:3000`, no secret, implicit grant off, admin consent granted), user flow
  `SignUpSignIn` (email one-time passcode, Display Name only) with the web app added.
- `.env` (git-ignored) filled with the public IDs; issuer and JWKS URL taken from the tenant's discovery document.

**What broke**
- Steps 4–6 were first done in the owner's **Default Directory** instead of the external tenant: the Azure portal
  and the Entra admin center each remember their own directory. The guide didn't warn about it; it now does, with
  a check of the directory label before Step 4. The leftover apps and user flow in the Default Directory are to be
  deleted by the owner once sign-in works.
- **The sign-in button did nothing** (first real test). The browser console showed MSAL's
  `endpoints_resolution_error`. Cause, read in the msal-common 16.17 source (`Authority.validateIssuer`): the
  tenant's discovery document names a tenant-ID-based issuer (`https://<tenant-id>.ciamlogin.com/<tenant-id>/v2.0`),
  while the app signs in via `belegflussdev.ciamlogin.com`. MSAL accepts a different issuer host only if it is in
  `knownAuthorities`. Fix: new variable `ENTRA_TENANT_ID`; both hosts are listed. Regression test first
  (`config.test.ts`, failed before the fix), then web lint, types, 27 unit and 5 browser tests pass. Verified in
  Chrome: the button now opens the Belegfluss Dev sign-in page (authorization code + PKCE, our API scope).
- My own slip: the first attempt to log this ran in the same command as the commit, failed on the line endings, and
  the commit went ahead without the log entry. Logged in a separate commit; checks and commits now run as separate
  steps.

**B2: first real sign-in (owner, email one-time code) and upload, verified**
- API log: `GET /me` 200, `GET /orgs/{org}/documents` 200, `POST /orgs/{org}/documents` 201. The verifier only
  accepts a token with a valid RS256 signature from the tenant's JWKS, the exact issuer, audience = API client ID,
  scope `access_as_user`, and `exp`/`tid`/`oid` present, so the real token passed all of these checks.
- Database: 1 user (only `idp_tenant_id` = our tenant ID and `idp_object_id`; no email or name), 1 organisation
  "My business", 1 owner membership, 1 document (`application/pdf`, 4,911 bytes, `received`), audit events
  `user.created`, `org.created`, `document.uploaded`.
- Storage: the blob at `orgs/{org}/originals/{sha256}` starts with `%PDF`, and its recomputed SHA-256 matches the
  database. The API log contains no file names.

**B3: manual end-to-end run with screenshots** (owner signed in; the rest driven in the owner's Chrome)
- Test data: official KoSIT test suite `xrechnung-3.0.2-testsuite-2026-08-31.zip` (5,586,900 bytes, SHA-256
  `1e81ef75…e3d7`), unpacked into the git-ignored `testdata/external/`. Files used: `01.01a-INVOICE_ubl.xml` (UBL)
  and `01.01a-INVOICE_uncefact.xml` (CII).
- Results, each with the server response from the API log:
  - UBL and CII test invoices added (201), shown as XML / "Received"
  - same UBL file again → "was already in your inbox" (200, no new row)
  - `notes.txt` → "This file type is not supported…" (415)
  - 21 MiB file (generated in the page, because the browser tool only uploads files under 10 MB) → "The file is too
    large." The browser stops it before upload; the server-side 413 is covered by API tests.
  - Language switch to German: navigation, messages, dates (24.11.2026, 01:07), decimal comma (9,6 kB), status
    "Eingegangen". Switched back to English afterwards.
- Database: 3 documents, 3 `document.uploaded` audit events; no rows for duplicates or rejected files. API log: no
  file names.
- Storage holds one extra blob (`orgs/aa5915c9…/originals/aaaa…`, 13 bytes, 2026-11-23 07:10): a placeholder from
  my Phase A storage check, not from the app. It belongs to no organisation in the database.
- Screenshots: `docs/milestones/evidence/m1-01` … `m1-05`. No email or name is visible; file names are test files
  and one PDF the owner confirmed as harmless.

**What broke**
- The "Uploading …" line stayed under the result and looked as if the upload were still running (only one request
  reached the API). Fixed: the result replaces the line. Regression test first; 28 unit tests pass.

**Next**
- Phase C: M1 docs (three parts + claims audit), ARCHITECTURE/COSTS updates, ADRs 0010–0013 for review, PR ready.

## 2026-11-24 — M1 Phase C: docs, claims audit, clean-up

**Done**
- Leftovers in the owner's Default Directory deleted (with the owner's approval): app registrations
  `belegfluss-api` and `belegfluss-web`, user flow `B2X_1_SignUpSignIn`. `aad-extensions-app` (created by Azure)
  kept.
- [docs/milestones/M1.md](milestones/M1.md): three parts, test evidence with CI links, screenshots, changes from the
  plan, what broke, claims audit (24 claims).
- Fixed during the audit:
  - ADR-0003: condition marked as met; implementation notes (`tid` + `oid`, issuer host)
  - ARCHITECTURE: data model and tenancy rule updated to what M1 built; i18n/API-client choices marked as decided;
    EU data location confirmed
  - ADR-0011: package size stated as measured; ADR-0012: test duration as measured
  - COSTS: M1 row (€0.00 measured) and the budget alert
  - README: status, screenshots, pointer to M1 evidence
- Clean-up: scanned for exported code that nothing imports. Only `defaultLocale` was exported without need; the
  export was removed. No dead code found in the API.
- Checks: API 63 tests (29.9 s), ruff, format, mypy strict; web lint, types, 28 unit tests. Link check: 46/46 public
  links, 5/5 private repo links (via `gh api`), all relative links and anchors.

**Open**
- Diagrams: both changed diagrams render on GitHub (checked in the branch view; mermaid-cli not installed).
- ADRs 0010–0013 wait for the owner's review. Interviews (M1 task 7) are still open.

## 2026-11-24 — M1 review outcome

**Decisions (owner)**
- ADRs 0010–0013 accepted.
- German UI keeps the informal "du" (recorded in ADR-0010).
- PR #2 approved for merge.
- **User interviews deferred.** The owner can't run them right now. M2's priorities follow the law and the official
  formats, so they don't depend on the answers. Choices that did depend on interviews stay at their safe defaults
  (ZIP + CSV export, no DATEV format yet). Interviews or a short questionnaire must happen before M5 (pilot
  onboarding). Risks U1/U2 stay open until then. Recorded in PLAN §3 and §4 (P2).

**Next**
- M2 planning: explain the approach, options and costs (first paid service: Azure OpenAI) before building.

## 2026-11-24 — M2a: reading and validating invoices

**Planning (with the owner)**
- M2 split into two PRs: M2a (deterministic, no cloud, €0) and M2b (LLM extraction, review, export; first paid
  service). Keyless Azure login for M2b via Azure CLI.
- M2b estimate shared before anything is created: gpt-5-mini Data Zone EU in Germany West Central, $0.275 / $2.20 per
  1M tokens (Azure Retail Prices API), about €2–4 for development (COSTS.md).

**Done**
- Spike: official KoSIT step-1 XSLT via saxonche on the 86-file suite: 86/86, 0 mismatches on BT-106/109/110/112/115,
  ~5 ms per file → adopted (ADR-0014). Evidence: `docs/research/evidence/xslt-spike-2026-11-24.*`.
- Five step-1 stylesheets vendored unchanged (Apache-2.0) with licence and source note.
- `scripts/fetch_test_data.py`: pinned, checksummed test suite into `testdata/external/`; cached in CI.
- Validator container (1.6.3 + configuration 2026-08-31, checksums as in M0, non-root, no GUI, health check).
  All 86 suite files accepted (median ~30 ms). Memory: 627 MiB at 512 MB heap; 256 MB handled the suite three times
  (446 MiB) but large attachments are untested, so 512 MB stays.
- Reading: classification by content, ZUGFeRD XML extraction, safe XML parsing (no network/entities, DOCTYPE
  rejected, UTF-8 only), invoice model named after EN 16931 terms. Synthetic UBL credit note and CII fixtures.
- Worker on Storage Queue (sweeper, poison queue, idempotent), results in `invoices` (summary + JSONB) and `findings`
  (ADR-0015), business checks with 30 `BF-` codes, curated DE/EN explanations for 22 official rules (texts taken from
  the configuration), KoSIT mandatory-details table read (research F29 updated).
- Web: list with summary and counts (polling), document page with official result, findings and invoice view.
- Compose: `validator` (no published port) and `worker`. CI: test data, real validator in tests, smoke test checks the
  validator is internal.
- Tests: API 202, web 37 + 5 Playwright; CI green on PR #7. Walkthrough with screenshots (`m2a-01` … `m2a-06`).

**What broke**
- A real receipt was reported as password-protected: it was encrypted with an empty password. Fixed (try the empty
  password first), regression test.
- ZUGFeRD MINIMUM showed "rejected": the configuration has no scenario for it (`noScenarioMatched`), and our own
  arithmetic was skipped. New outcome `no_scenario`, our checks run, real rejections always need review. Regression
  tests.
- The newest Azure queue SDK uses an API version Azurite doesn't list: tests now run Azurite 3.38.0 with
  `--skipApiVersionCheck`, like Compose.
- `ADD <url>` files are root-only in Docker; the non-root validator couldn't read its jar. The Docker SDK can't build
  `ADD --checksum`, so the test fixture builds with the docker CLI.
- Azure's minimum visibility timeout is 1 s; the poison test waits accordingly.
- My process: several scripted edits failed on line endings or reformatted text; all were caught by exact-once checks
  before anything was committed.

**Next**
- Owner reviews ADR-0014/0015 → merge PR #7. Then the M2b plan (Azure CLI install, explicit yes before creating Azure
  OpenAI). Open: Dependabot PRs #3–#6 (two are major runtime upgrades: Python 3.15, Node 26), unit codes shown as
  words.

## 2026-11-24 — M2a review outcome

- Owner accepted ADR-0014 and ADR-0015 and approved PR #7 for merge.
- Next: M2b plan (LLM extraction, review, export).

## 2026-11-24 — M2b steps 1–2: review, approval, export, AI reading (no Azure yet)

**What was done**
- Plan approved with the owner: Claude runs documented `az` commands only after an explicit yes at that moment;
  only synthetic documents go to Azure OpenAI; approving with open errors is allowed after a confirmation.
- Step 1 (commit `9b4fc36`): status `approved`, `field_reviews` table and migration, corrections for AI-read invoices
  (checks re-run, audit log with field names only), approve/reopen, export `ZIP` of byte-identical originals plus
  `summary.csv` (UTF-8 BOM, `;`, comma decimals, CSV-injection guard). Web: review form, approval box, export box.
- Step 2 (commit `11168bd`): `extraction` package. Page images and text layer (EXIF rotation, metadata dropped),
  strict structured-output schema, Azure v1 client (keyless, no tools, `store=False`), fake for tests. Verification by
  code: IBAN checksum, VAT ID shape, plausible dates, values present in the text layer. AI-read documents always need
  review; tokens and time stored; transient AI errors retried.
- Step 3 prepared, nothing created in Azure: `scripts/azure/dev-openai.ps1` (every command checked against Microsoft
  Learn), `compose.ai.yaml`, `scripts/run-ai-worker.ps1`, `docs/setup/azure-openai-dev.md`, opt-in live test.
- Tests: API 242 passed, web 45 passed.

**What broke**
- Amounts in the PDF text were matched as text fragments, so `0,00` was "found" inside `340,00`. Found by the
  prompt-injection test. Now amounts are read from the text as whole numbers. Regression test; the ZUGFeRD
  PDF-vs-XML check uses the same function.
- The test first imported `httpx`; the openai SDK 3.x uses `httpx2`.

**Learned**
- A custom subdomain is required for Entra ID sign-in and can't be changed later. Microsoft's key-switch-off page shows
  PowerShell/Bicep only, so the script uses the generic `az resource update --set` and reads the value back.

**Next**
- Owner installs the Azure CLI and runs `az login`. Claude checks model offer and quota read-only, shows the script,
  and creates the resource only after the owner's yes. Then live runs, measured cost, docs, PR.

## 2026-11-24 — M2b steps 3–4: Azure OpenAI created, model changed, first live run

**What was done**
- Owner installed the Azure CLI. `az login` first failed: the Default Directory (where the subscription lives) needs
  multi-factor sign-in; `az login --tenant <id>` worked.
- Read-only checks: provider `Microsoft.CognitiveServices` was not registered; quota for **gpt-5-mini Data Zone
  Standard was 0** in Germany West Central and six other EU regions. gpt-5.4-mini (2026-03-17) had 200.
- **Plan change (with the owner):** gpt-5.4-mini instead of gpt-5-mini. About 2.5× the token price, but EU Data Zone
  quota now and a later retirement (2027-09-21 vs 2027-07-13). Rejected: waiting for a quota request; Global Standard
  (processing outside the EU). Recorded in COSTS.md; ADR-0016 will record it.
- After the owner's yes: provider registered, `scripts/azure/dev-openai.ps1` run. Read back: keys off, Data Zone
  Standard, capacity 20, role only on this resource, nothing else in the group.
- Live run on 4 synthetic documents: all fields right; misprinted VAT caught (`BF-VAT-AMOUNT`); the injected
  instruction ignored; $0.0172 in total ([evidence](milestones/evidence/m2b-live-run-2026-11-24.md)).

**Learned**
- "Offered in a region" (region table, `model list`) and "usable" (quota) are different things. A new pay-as-you-go
  subscription can have 0 quota for an older model. Check `az cognitiveservices usage list` before planning a model.
- Before the AI worker ran, checked that no local document is in `received`/`processing`, so the sweeper can't send
  the owner's real receipt.

## 2026-11-25 — M2b step 5: walkthrough, two bugs fixed, docs

**What was done**
- The computer had restarted: Docker Desktop and the host AI worker were gone. Restarted both; `az login` still valid.
- Before the AI worker ran: no local document in `received`/`processing`, so nothing old (the owner's real receipt)
  could be sent to Azure.
- Walkthrough in the owner's Chrome. The owner signed in with the one-time code; Claude did the rest with **synthetic
  files only** (`testdata/external/m2b-walkthrough/`, git-ignored):
  - two plain PDFs and a "phone photo" read by AI within seconds
  - wrong VAT → 2 errors
  - the same invoice number → duplicate hint
  - a demo correction (due date) stored before/after in `field_reviews` and audited
  - approve with and without acknowledgement
  - export of November: 2 originals byte-identical (SHA-256), CSV with BOM and the open findings
- Docs: ADR-0016 (AI extraction) and ADR-0017 (review, approval, export), both proposed; `M2b.md` with claims audit;
  ARCHITECTURE (data model as built, decisions, Azure facts), README, PLAN, THIRD_PARTY.
- Tests: API 243 passed (1 live test skipped), web 47 + 5 Playwright, build OK. Link check: 111 relative and 46 web
  links resolve.

**What broke**
- **A correction hid the duplicate warning:** the re-check ran without the duplicate lookup. Regression test first,
  fixed (`b6e5542`).
- **Times were shown in UTC** (container zone): 03:34 showed as 2:34. Now `Europe/Berlin`. The first regression test
  passed by accident on this laptop (German zone), so it now asserts the setting itself (`f73bf28`).
- The start page still said the export was "coming soon". Fixed.
- Chrome screenshots time out while the Chrome window is in the background; clicks did not reach the page either.
  Used the page's own events instead; only 3 screenshots so far.

- PR #9 opened. The secret scan failed on a false positive (`../../etc/passwd` in a test matched the generic-key
  rule). Added `--verbose` to see where (values stay redacted), changed the test to `etc/hosts`, and listed the one
  historical fingerprint in `.gitleaksignore`. All CI checks green afterwards.

**Next**
- Owner: review ADR-0016/0017 and the PR. Check the Azure cost view for a base fee (claim 13 in M2b.md).
- Optional: more screenshots (correction history, approved state, German view) when Chrome is in front.

## 2026-11-25 — M2b review outcome

- Owner accepted ADR-0016 and ADR-0017 and approved PR #9 for merge. M2 is done.
- Next: M3 plan (labelled evaluation set, field-level accuracy, Document Intelligence baseline, CI gate). Open:
  Azure cost view (base fee, M2b claim 13), Dependabot PRs #3–#6, unit codes shown as words.

## 2026-11-25 — M3: evaluation and quality gates

**What was done**
- Plan approved with the owner: Document Intelligence F0 as a baseline, live evaluation from GitHub via OIDC, the
  dataset as a private release asset.
- `eval/` project (own lockfile):
  - strict metrics with Wilson intervals; recordings and replay through the production mapping and checks
  - gate: fails on lower numbers, a changed prompt fingerprint or a changed dataset
- **Dataset `eval-dataset-v1`, 206 documents** (dev 79 / test 127, split by source):
  - 86 official KoSIT suite files rendered with the official `xr-pdf.xsl` + Apache FOP 2.12 (SHA-512 pinned
    container)
  - 80 seeded synthetic invoices in 4 HTML templates, printed by Chromium
  - 40 photo/scan variants
- After the owner's yes (`scripts/azure/dev-eval.ps1`), read back afterwards:
  - gpt-5.4-mini capacity 100
  - Document Intelligence F0 with keys off
  - managed identity + federated credential for the `eval` environment
  - roles on single resources
  - GitHub environment `eval` (main only) with variables
  - release `eval-dataset-v1`
- **Dev work (79 documents):**
  - prompt v1 → v2: till receipts are invoices; the IBAN is the payee's account
  - code rule: amount due = total when no separate amount due is printed
  - document accuracy 55.7 % → 77.2 %
  - ablations: reasoning effort medium 73.4 % at +64 % cost; images only 62.0 %
- **Held-out test (127 documents, once): 71.7 %** (95 % CI 63.3–78.8 %), $0.0054 per document. Set as the baseline.
- **Demo regression PR #10** ("German notation only" amount parsing): the eval gate failed in CI (document
  accuracy 3.1 % vs 71.7 %), and the PR was closed unmerged.

**What broke**
- The trial run scored 0 %: the official test files use placeholders ("[Seller name]"), which the model rightly
  leaves out. Placeholders now count as empty on both sides (documented convention).
- Till receipts were answered as "not an invoice", so the pipeline dropped them: a real product bug, found on dev.
- Most invoices print one total and no "amount due", so the export had no amount due. Now derived by code.
- The first synthetic build wasn't repeatable (an unseeded English Faker); a test now checks repeatability.
- FOP: fonts are resolved next to the input file and the cache wanted a writable folder. Solved without changing
  the official configuration.
- On the demo PR the eval unit tests failed first, so the gate step didn't run. The gate now always runs, so its
  numbers are visible.

**Learned**
- The text layer is worth +15 points at the same cost; more reasoning was worse and dearer.
- Missing values (null) dominate the remaining errors, and code can't verify a value that wasn't read: the catch
  rate is only 16.7 %. Missing required details still show up as mandatory-detail hints.

## 2026-11-25 — M3 review outcome

- Owner accepted ADR-0018 and ADR-0019 and approved PR #11 for merge. M3 is done.
- Found before the merge: a second live run on the same day with the same prompt got the same folder name as
  the committed baseline run, so it would have overwritten those recordings, and `eval-live` picked the newest
  folder by time, which could be the wrong run. Fixed with a regression test: a new run gets a free name
  (`-2`, ...), writing refuses an existing folder, and the workflow uses the name the run prints.
- Next: the first `eval-live` run from GitHub (OIDC, from `main`, cap $2), linked in M3.md (claim 11). Then the M4
  plan (Azure with Terraform). Open: Azure cost view (no base fee; M2b claim 13, M3 cost claims), Mermaid rendering
  on GitHub (M3 claim 19), Dependabot PRs #3–#6, unit codes shown as words.

## 2026-11-25 — First live evaluation from GitHub (after the M3 merge)

**Done**
- PR #11 merged. First `eval-live` run (run 45561359881) **failed at the Azure sign-in**: `AADSTS700213`, no
  matching federated identity record. No AI call, nothing spent.
- **Cause:** GitHub's immutable OIDC subject claims. Repositories created after 2026-07-15 present
  `repo:OWNER@OWNER-ID/REPO@REPO-ID:environment:eval`; this one was created on 2026-11-23. The credential trusted
  the name-only subject, which can never match. Checked against the GitHub changelog (2026-04-23) and Microsoft's
  migration guide; the presented subject is printed by `azure/login`.
- **Fix (after the owner's yes):** `az identity federated-credential update` on `github-eval` with the immutable
  subject, same issuer and audience; read back (one credential). `dev-eval.ps1` now builds the subject from the
  GitHub IDs and reads it back. ADR-0019 has a dated update; the decision stands.
- **Second run (45564923717): green.** OIDC login, dataset checksums ok, 127/127 documents, **$0.690**, recorded as
  `…-p97843178-2` (the run-name fix worked). **74.8 %** (95 % CI 66.6–81.5 %) vs the baseline run's 71.7 %.
- New: multi-run reports show which documents changed result (`metrics.agreement`, with a test).
  `eval/reports/test-repeat.md`: 87 right in both, 28 wrong in both, **12 of 127 changed**.
- M3 AI spend now about **$3.41** (limit €8).

**Learned**
- Read the claim the token actually presents (it is in the log) before trusting a tutorial's subject format.
- The same model, prompt and documents move by about 3 points between runs. Gate on replays; judge live runs by
  their interval.
- `azure/login` echoes the client, tenant and subscription IDs in the log. Fine while private; decide before the
  repository goes public (M4).

**Next**
- Owner approved PR #12 (OIDC subject fix, ADR-0019 update, repeat-run evidence) for merge.
- Then the M4 plan. Open: Azure cost view, Mermaid rendering (M3 claim 19), Dependabot PRs #3–#6.

## 2026-11-26 — M4a: Azure foundation with Terraform, dev environment, release pipeline

**Decided with the owner (2026-11-25)**
- **Budget:** careful path, about €12–15 for the whole project. The €10 is a monthly alert, not a cap.
- **Split:** M4a (dev) and M4b (prod, approval, going public).
- **No custom domain** before M5.
- **Free tiers:** one free-tier PostgreSQL B1MS and one Standard registry (12 months for new pay-as-you-go
  customers), shared by dev and prod; everything scales to zero.

**Built**
- **App, test first:**
  - Storage via Managed Identity.
  - Database sign-in with an Entra token as password (tested against real PostgreSQL with a password-free URL).
  - Migrations as their own step (Compose `migrate` service, Azure job).
  - One-shot `python -m belegfluss.sweep`.
- **Worker fixes for scale-out:**
  - It took 4 messages × 300 s visibility while one document can take 390 s, so a second replica could read a
    document twice.
  - Now: 1 message, 900 s visibility, and retry after 30 s on a transient error.
- **Terraform:**
  - `infra/bootstrap`, `infra/shared` (owner) and `infra/environment` (pipeline).
  - Imports of the M1 budget and the M2b/M3 AI resources.
  - ABAC-limited role grants for the pipeline.
  - `prevent_destroy` on everything with data.
- **CI:**
  - `infra.yml`: fmt, validate, tflint, Trivy config.
  - `deploy.yml`: tests as reusable workflows → build once → Trivy + SBOM → push → apply → migrate → deploy →
    smoke test.
- **Applied after the owner's yes:**
  - bootstrap (17 resources) and shared (11 imports, registry, database, identities, grants)
  - database roles
  - GitHub environment `dev`
  - SPA redirect URI (the owner, in the portal)

**What broke**
- **PostgreSQL region:**
  - Germany West Central refused it ("Provisioning is restricted in this region").
  - West Europe refused new customers.
  - Sweden Central had no B1ms capacity, twice.
  - **North Europe worked:** apps and data now run there (ADR-0021).
  - Azure's pre-flight validation passed everywhere, so it couldn't predict any of this.
  - A failed creation keeps the name reserved in its region, so the region is now part of the server name.
- **Admin role name:** Azure cuts the Entra admin's role name to PostgreSQL's 63 characters, which caused a
  perpetual replacement until Terraform did the same.
- **First release run:** Trivy blocked it.
  - `libzstd1` needed a Debian security update.
  - Five HIGH findings were in libraries bundled inside the base image's pip.
  - Now OS updates are applied at build time and pip, npm, corepack and yarn are removed from the runtime images.
- **Migrate polling:** used the wrong CLI argument names. The migration itself had already succeeded.
- **Drift after deploy:**
  - Azure adds a Consumption workload profile, now declared.
  - azurerm 5.15 reads the identity-based queue rule back without its identity, so the rule is set at creation and
    ignored afterwards; Azure shows it with the identity and no secret.
  - Now `terraform plan` shows no changes after a deploy.
- **tflint** found missing `prevent_destroy` on the state storage.
- **Trivy config** flagged storage without network rules: accepted inline with the reason until private
  networking (M9).

**Learned**
- Offered is not the same as available. For a new tenant the only reliable test is a real creation, and a failed
  attempt is free.
- A drift check right after apply (`plan -detailed-exitcode`) finds the provider and platform quirks that
  `validate` can't.
- Image scanning findings often come from tools the app doesn't need at runtime.

## 2026-11-26 — M4a review outcome

- Owner accepted ADR-0020, ADR-0021 and ADR-0022 and approved PR #13.
- Before the merge: the temporary `m4a-azure-dev` push trigger in `deploy.yml` and the branch exception in the GitHub
  environment `dev` were removed, so dev deploys only from `main` again.
- **Next:**
  - the first release from `main`
  - the Azure cost view in 1–2 days (free tier applied, no management fee)
  - the M4b plan (prod, manual approval, budget alert test, repository public)

## 2026-11-27 — First bill check; M4b part 1: ready to go public

**Bill (Cost Management query, month to date):**
- PostgreSQL B1MS and the Standard registry run on "Free" meters at €0.
- Container Apps shows no meter, so there is no management fee.
- **€3.07 total**, all Azure OpenAI tokens from M2b/M3. This matches the token estimate and confirms the open cost
  claims of M2b and M3.

**Plan for M4b (approved 2026-11-27):** two PRs. On GitHub Pro, environment required reviewers only work in public
repositories, so the repository goes public before prod gets its approval gate.

**Decided with the owner:**
- MIT licence (holder: the GitHub handle)
- own prod External ID tenant
- noreply email from now on, history kept
- delete the runs that show Azure IDs after saving excerpts, and mask identifiers from now on
- cover the receipt file name in screenshots

**Checked:**
- No personal terms in any committed file version.
- 179 commits carry the owner's email in metadata.
- 10 deploy and eval-live runs print the IDs.
- 5 screenshots showed the file name of the owner's own receipt.

**Built (part 1):**
- ADR-0023 (proposed)
- `LICENSE` (MIT), `SECURITY.md`, THIRD_PARTY with build and infrastructure tools
- the receipt file name covered in 5 screenshots
- redacted excerpts of all 10 runs (`evidence/runs-m3-m4a.md`), with the M3/M4a links pointing there
- workflows read IDs and resource names from environment secrets; only image digests pass between jobs, because
  GitHub drops job outputs that contain a secret
- `github-env.ps1` and `dev-eval.ps1` set secrets via stdin
- the repository's commit email is now the GitHub noreply address

## 2026-11-27 — M4b part 1 finished: the repository is public

- PR #14 merged. The dev and eval identifiers moved from variables to environment secrets.
- **Incident: a byte-order mark in the secrets.**
  - The first runs after the switch failed at the Azure sign-in.
  - Cause: Windows PowerShell 5.1 sends piped text to native programs in `[Console]::InputEncoding` (UTF-8 with a
    byte-order mark) and adds a line break, so `gh secret set` stored both as part of each value.
  - Setting `$OutputEncoding` first did not help (tested). The fix is to pass values with `--body`
    (`fix(scripts)` commit).
  - Two of the failed runs printed the name suffix once, because the broken value no longer matched the masked one.
    Both runs were deleted.
- Verification run: green; 148 masked values in the log, and no ID, suffix or byte-order mark visible.
- **12 runs deleted permanently** (after the owner's yes): the 10 that printed Azure IDs, and the 2 from the incident.
- Release notes of `eval-dataset-v1` now name KoSIT and the Apache-2.0 licence.
- **The repository is public** (checked anonymously).
  - Private vulnerability reporting is on.
  - A ruleset on `main` blocks deletion and force pushes, allows changes only through pull requests, and requires the
    `gitleaks` check.
- **Learned:** in Windows PowerShell, never pipe a value into a native program when the exact bytes matter.

## 2026-11-29 — M4b part 2: prod set up (sign-in tenant, infrastructure, GitHub environment)

The owner approved the part-2 plan and asked for the prod tenant to be created as well.

**Sign-in tenant, by script instead of by hand (ADR-0024, proposed):**
- `scripts/azure/entra-tenant.ps1` makes one ARM call (`Microsoft.AzureActiveDirectory/ciamDirectories`). The
  settings match dev's: geography Europe, country Germany, billing per monthly active user.
- `belegfluss.onmicrosoft.com` was taken (checked with the name availability API), so prod's domain is
  `belegflussapp`.
- The tenant was ready after about a minute. The portal says "up to 30 minutes".
- **Mistakes found while running:**
  - PowerShell 5.1 turned the expected "not found" answer on stderr into a fatal error. Fixed by handling it inside
    the lookup function.
  - A tenant created by API is named after its domain prefix, while dev's (made in the portal) is named after its
    full domain. The first version only looked for the full name and kept waiting. The script now tries both.
- `scripts/azure/entra-signin.ps1` sets up the rest through Microsoft Graph:
  - `belegfluss-api`: `access_as_user`, admins only, version-2 tokens
  - `belegfluss-web`: single-page app, no secret, no implicit grant
  - admin consent
  - user flow `SignUpSignIn`: email one-time code, display name only
- **How:** the Azure CLI got a Graph token for the new tenant from the owner's existing sign-in, with no new login.
  Dev's tenant was read first and copied: same grants, same flow settings.
- **Deliberately different from dev:**
  - no `localhost` redirect; prod's own address is added once it exists
  - no unused Graph permission on the API app
- Run twice: the second run created nothing.
- The public metadata shows the issuer format the API expects and data location `EU`.

**Infrastructure:**
- **bootstrap: 7 added.** Prod's resource group, state container, deploy identity with its OIDC trust for
  environment `prod`, and 3 roles.
- **shared: 4 added.** Prod's app identity, its pull right, and the pipeline's two limited rights. **No push right
  for prod:** only dev's pipeline pushes images.
- Both plans showed no change or destroy before applying, and "No changes" afterwards.
- `db-roles.ps1 -Environments prod`: database `belegfluss_prod`, reachable only by prod's app identity.
- `infra/environment/ai.tf`: prod creates its own Azure OpenAI account (keys off, same model and Data Zone as dev)
  on its first deploy.

**GitHub:**
- Environment `prod`: `main` only, the owner as required reviewer, 5 secrets, 7 sign-in variables.
- `can_admins_bypass=false` is not in the REST reference, but the API returned it as `true` and accepted `false`.
  Without it, an admin could deploy without the approval. It is now in `github-env.ps1`.
- **Pipeline:** the deploy job moved into the reusable `deploy-environment.yml`, which `deploy.yml` calls for dev and
  then for prod with the same digests. The run-wide lock became one lock per environment, so a prod release waiting
  for approval doesn't block dev.

**First prod release (same day):**
- PR #15 merged. **The deploy run failed at startup:** a called workflow can't have more token rights than its
  caller, and the new caller jobs had only `contents: read`.
  - Fixed in PR #16: the caller jobs grant `id-token: write`.
  - Checked before merging with a manual run on the branch, which started normally and was cancelled; both
    environments accept `main` only, so it couldn't deploy.
- **dev deployed through the reusable workflow:** environment secrets reached it, "No changes", smoke test passed,
  104 masked values and no identifier visible.
- **The owner approved prod. Terraform created 11 of 17 resources**, among them storage, logs and prod's Azure
  OpenAI account with its deployment and role.
- **Then:** "MaxNumberOfRegionalEnvironmentsInSubExceeded: the subscription cannot have more than 1 Container App
  Environments in North Europe."
  - The usage API showed a limit of 1 in every EU region checked.
  - An automatic quota increase to 2 (Microsoft.Quota API, after registering the provider) was refused with
    `ContactSupport`.
- **Decided with the owner (first attempt):** prod's Container Apps environment, apps and jobs in Germany West
  Central, with the data in North Europe, about 27 ms away. Merged as PR #17.
- **The second prod release failed too:** `MaxNumberOfGlobalEnvironmentsInSubExceeded`, "cannot have more than 1
  Container App Environments".
  - The limit is for the whole subscription.
  - The usage and quota APIs show only per-region items, so the per-region numbers I relied on were misleading.
  - I should have tested a second environment before recommending another region.
- **Decided with the owner (second attempt):**
  - The owner files a free quota ticket for 2 environments in North Europe.
  - The region change is reverted, so prod's apps will run next to the data.
  - Until the quota is raised, dev is the live demo. The waiting prod deployments get rejected rather than
    approved.
  - If the ticket is refused, prod's apps join dev's environment (fallback in ADR-0024).
- **Learned:**
  - Quotas of a new subscription can be far below the documented defaults, and pre-flight checks don't show them.
  - Read the usage API before planning a second environment.
  - Treat an unexplained "1" as possibly global.

## 2026-12-02 — M4b part 2: quota request filed, budget alerts tested

**Quota request (filed 2026-11-29, at the owner's request):**
- Portal, Help + support. Issue type "Service and subscription limits (quotas)", Container Apps, Managed Environment
  Count, North Europe, from 1 to 2.
- Basic plan, so it's free. Severity C. Diagnostic access to the resources was declined.
- 2026-11-30: a support engineer passed it to Microsoft's internal team for approval.
- Still open on 2026-12-02. The usage API still shows a limit of 1.

**Budget alert test: passed.**
- **Setup:** a temporary €1 budget on `rg-belegfluss-ai-dev`, alert at 100 % of actual cost.
- **Result:** Azure generated the alert on 2026-11-29 07:23 UTC (evaluated: €3.07). The email from
  `azure-noreply@microsoft.com` was in the owner's mailbox (checked 2026-12-02).
- The temporary budget was deleted on 2026-12-02. Only the €10 monthly subscription budget remains.

**A forecast alert from the €10 budget (2026-12-01): "forecasted to reach 11,92 €".**
- **Actual daily costs** (Cost Management query, 2026-11-20 to 2026-12-02, by resource group and service):
  - €3.05 on 2026-11-25, Azure OpenAI in `rg-belegfluss-ai-dev`
  - every other day under €0.01
  - Container Apps, PostgreSQL and the registry: €0 (free offers)
- **Reading:** the forecast extrapolates a short history that has one expensive day, so this is a false alarm. It
  does show that the forecast notification works too.

**Entra recommendations for the prod tenant (emails, 2026-12-02):**
- "Designate more than one global admin"
- "Do not allow users to grant consent to unreliable applications"

Noted for M9 (hardening); not changed now.

**Learned:** on a young subscription, a budget forecast overshoots after one expensive day. Read the actual daily
costs before reacting.

## 2026-12-03 — M5a: the first release refused the worker update; fixed

**M5a merged (PR #20, 2026-12-02 22:38 UTC). The release stopped on dev:**
- Tests, build and image scan passed.
- Terraform created Application Insights, its role, the 4 alerts and the workbook, and updated api, migrate and
  sweep.
- **Azure refused the worker update:** `ContainerAppScaleRuleMissingAuth` (the queue rule had no identity). The run
  stopped before migrations and images; prod was skipped, so there was nothing to reject.
- **Read-back on 2026-12-03:** all 4 apps on the previous images and running; the worker's rule still with its
  identity. Users weren't affected.

**Cause (from the azurerm 5.15.0 source):**
- On every update, the provider sends the whole template, rebuilt from Terraform's state.
- M4a ignored the worker's queue rule after creation, because the provider reads it back without its identity.
  So the state held a rule without identity, and the first worker update (the telemetry settings) sent it to Azure.
- Upstream: #31530 (identity on `azure_queue_scale_rule`) is still open; its fix PR was closed unmerged.

**Fix (ADR-0026, the owner chose option 1 of 3):**
- Stop ignoring the rule. Every apply now sends it with the identity, as at creation.
- Cost: every plan shows the worker as "1 to change".
- **Smoke test:** fails if the worker's queue rule has no identity or has a secret. Checked against dev, plus a
  negative case.
- **Local `terraform plan` for dev:** only the worker changes. The rule without identity is removed and the rule
  with `identity_id` is added, plus the 2 telemetry settings.
- Incident: `docs/incidents/2026-12-02-dev-release-refused-worker-update.md`.

**Learned:** a clean `terraform plan` proves nothing about an ignored attribute. When a workaround ignores
something, also test an update of that resource.

**Later on 2026-12-03: PR #21 merged. Dev deployed (smoke test with the new rule check passed); the owner rejected
prod.**
- **Read-backs:**
  - Application Insights is workspace-based with `DisableLocalAuth = true`.
  - The app identity has Monitoring Metrics Publisher on it.
  - 4 alerts are enabled, each with the action group.
  - The workbook "Belegfluss dev" exists.
  - The worker's rule has its identity and no secret.
- **Drift check:** `terraform plan` shows exactly the one expected change, the worker's rule (ADR-0026).
- **Error-logs alert dimension, verified:** `trace/severityLevel` carries numbers ("1" for the first info records),
  so `["3", "4"]` means Error and Critical.

**First data from dev showed four bugs in the M5a build:**
- **About 1,000 rows in the first 8 minutes,** mostly noise:
  - health checks: `GET /health` plus 3 internal FastAPI spans each
  - the worker's empty queue polls: 3 rows each
- **Cause of the health-check noise:**
  - `main.py` imported `FastAPI` before the distro replaced the class, so the standard instrumentation never
    wrapped the app.
  - FastAPI 0.165's own built-in telemetry switched itself on instead. It ignores the exclusion, adds internal
    spans, and its log records include exception messages.
  - None of its log records or exceptions had reached Application Insights (checked AppTraces, AppExceptions).
  - The privacy test had passed on FastAPI's own spans, not on the setup it was meant to test.
- **False alerts in waiting:**
  - Each worker start counted two "failed" calls: `create_queue` on queues that exist raises inside the SDK.
    Two starting workers would have set off failed-dependencies.
  - Every 4xx counts as a failed request: `requests/failed` already showed 2 × 401, from the smoke test.
- **Fixed, regression tests first** (4 new tests, all failing before the fix):
  - FastAPI is instrumented per app, without health checks or send/receive spans. FastAPI's own telemetry is off.
  - Empty polls aren't traced (azure-core `tracing_options`).
  - The worker checks before it creates a queue.
  - The failed-requests alert excludes the API's 4xx codes.
- **A flaky test, found on the way:** the poison-queue test failed 1 in 4 runs even without these changes. A
  message hidden for 1 s was sometimes still hidden after 1.2 s in Azurite. The test now waits up to 5 s for it.
- **Tests:** API 265 passed, 1 skipped (the live AI test); ruff and mypy clean. The pipeline tests passed 4 times
  in a row.
- **Local `terraform plan` for dev:** 3 changes:
  - the API loses the now-unused exclusion setting
  - the worker rule (expected)
  - failed-requests gains the 4xx exclusion

**Learned:** a test that sets up its own instrumentation can pass while production runs different code. The test
fixture now goes through `create_app`'s real telemetry path.

**PR #22 merged; dev deployed; prod rejected by the owner. Walkthrough on dev** (owner signed in; Claude uploaded
`01.02a-INVOICE_ubl.xml` from the official KoSIT suite and the synthetic `rechnung-haustechnik-schaefer.pdf`):
- **XML:** €12.60, "Checked". The first attempt was retried while the validator started from zero (about 55 s).
- **PDF:** read by Azure OpenAI, €447.40, "Please check".
- **Noise gone:**
  - no `/health` spans
  - no internal FastAPI spans
  - no idle polls
  - no failed `create_queue`
- **One trace per document:** the XML's upload `POST`, its queue message, the worker's retry warning and
  "process document" share one operation ID, with blob, validator, database and queue calls inside it.
- **Privacy search, telemetry since 10:00 UTC** (all App Insights tables plus console and system logs, 2,160 rows):
  0 rows with the file names, the company name, the invoice number, the amount or a bearer token.
- **Two more bugs:**
  - **Missing job spans:** the PDF's job (with its AI call) and the XML's first attempt were not recorded.
    - **Cause:** the distro's default sampler is rate-limited (5 traces per second, measured over 0.1 s), and it
      also decides for spans with a remote parent. A burst after a worker start dropped the first jobs with all
      their calls.
    - **Test, written first:** the real setup in a child process kept 1 of 51 spans before the fix.
    - **Fix:** fixed-percentage sampling at 100 %, as documented in the distro's README.
  - **API console log:** the Azure SDK logged every HTTP request with headers.
    - 730 lines (278 KB) in 15 minutes, mostly the telemetry exporter's own uploads; credentials were `REDACTED`.
    - **Fix:** the `azure` logger at WARNING, as the worker and the sweep already had. A test was written first.
- **Tests:** API 267 passed, 1 skipped (the live AI test); ruff and mypy clean.
- **Still to check on dev after this fix:** one PDF, to see the AI path in a trace and repeat the privacy search
  over it.

**Learned:** a sampler's default can silently drop exactly the rare, important spans. For a small app, keep every
trace and let the daily cap bound the cost.

**Prod live (M4b done).**
- PR #23 merged, and dev deployed.
- **The owner approved prod by mistake and cancelled mid-apply**
  ([incident](incidents/2026-12-03-prod-approved-by-mistake.md)).
  - The run had created prod's Container Apps environment. **So the quota was raised:** the usage API shows a
    limit of 20.
  - It left prod's state locked, and 5 resources (the environment and 4 alerts) outside the state.
  - **Repair, with the owner's OK:** force-unlock with the lock's ID, `terraform import` of the 5, then a read-only
    plan: 6 to add, 0 to change, 0 to destroy.
- **Deliberate release, 10:46–10:50 UTC:**
  - 6 added, migration and smoke test passed; the same image digests as dev
  - read-backs: prod uses only its own database, AI, storage, tenant and App Insights, and its identity has rights
    only on them
  - drift: only the worker's rule (ADR-0026)
- **Sign-in:** `entra-signin.ps1` set prod's redirect, with the owner's choice that Claude runs it. The printed IDs
  match prod's settings. The owner signed in on prod for the first time.
- **Walkthrough on prod:**
  - XML `01.01a`: €336.90 "Checked", after one retry while the validator started (about 87 s)
  - synthetic PDF: €447.40 "Please check", read by prod's own AI account (2,090/404 tokens, about $0.004)
  - 3 of 3 job spans present, the AI call inside the trace
  - privacy search: 0 of 1,064 rows
- **Uptime probe** now targets prod (repository variables); a manual run passed.
- **Not yet in the README:** the prod link. Anyone could sign up, and the privacy policy, Impressum and consent come
  in M5b.

**Alert drill on dev** ([record](incidents/2026-12-03-drill-validator-down-on-dev.md)):
- **11:09 UTC:** the validator revision was deactivated.
- **11:13:32:** one official XML was uploaded. The worker made 5 attempts, 30 s apart; each validator call failed
  (HTTP 404) and logged a warning.
- **11:16:45:** the worker gave up: 1 failed job and an ERROR log.
- **11:17:47:** the validator was reactivated. The next XML, uploaded at 11:18:01, was processed at 11:18:03.
- **Alerts:**
  - `error-logs` fired at 11:19:45, and `failed-dependencies` at 11:21:11.
  - Both resolved by themselves, at 11:43:48 and 11:46:16.
  - The action group ran 4 times ("ActionsTriggered" in each alert's history).
  - `failed-requests` (1 failure) and `exceptions` (0) stayed quiet, as designed.
- **No email arrived, and the drill found why:**
  - **Checks:** the action group's address is the same one the budget alerts reach, and its receiver shows
    "Enabled".
  - **Mailbox search, with the owner's OK:** no alert email, only "Verify your email for Azure Monitor action
    group" from 2026-12-02 22:14 UTC, one minute after the shared apply saved the group.
  - **Cause:** Azure Monitor now delivers email only to addresses verified with a one-time code within 30 minutes
    ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/action-groups)). The code
    expired unused, so no alert email from dev or prod could arrive.
  - **Budget emails still worked,** because budgets email the address directly.
  - **Fixed in the docs:** the setup guide step, a runbook check, and a dated note in ADR-0025.
  - **Open:** the owner verifies (Resend), then a test notification is sent.

- **Cost check (Cost Management):** €3.08 since 2026-11-01, €3.07 of it AI tokens from 2026-11-25; every other day
  about €0.001.

**Learned:** an alert path is proven only by an email that arrives. "Enabled" and "linked" were both true and still
not enough.

**Alert email verified (M5a closed):**
- The portal showed "Email verification: Pending": that status is only in the portal, not in the CLI read-back.
- Claude selected Resend (22:49 UTC), and the owner entered the code (22:50).
- The action group's test alert was "Complete", and the email arrived at 22:52.
- Drill record resolved; M5a claim 5 confirmed.

**M5b built (PR #25, ADR-0027):**
- **Decided with the owner:**
  - an Impressum with the owner's own address, read at runtime from GitHub secrets and never in git
  - sign-in accounts deleted by an owner script
  - no browser telemetry, so no cookie banner
  - an optional, unticked research consent
- **API:**
  - **The terms gate:** organisation routes answer `403 terms.required` until the current version is accepted;
    `/me` routes stay open.
  - **Export:** `GET /me/export`, a ZIP of every original, `data.json` and an explanation.
  - **`DELETE /me`:**
    - one transaction: the organisation cascades, the user goes, and a `signin_deletions` row is left
    - the blobs go after the commit
    - the sweep removes leftover blob folders, at most 10 per run
- **Web:**
  - public Impressum, privacy policy, and terms with the AVV and TOMs (German binding, English translation)
  - a footer with a feedback link
  - the acceptance card
  - Settings → Your data
- **Scripts:** `impressum.ps1` (the owner sets the secrets) and `signin-deletions.ps1` (Graph delete, including the
  recycle bin). The smoke test checks the legal pages, a filled Impressum, and CORS for DELETE.
- **Tests:**
  - API 287 passed, 1 skipped
  - web 60 unit and 8 Playwright tests
  - CI green on PR #25
- **Written first, then fixed:**
  - a test that searched a compressed ZIP for a marker
  - a `file:` URL in jsdom
  - straight quotes in JSX text
- **Found while planning:** the migrations run as the app identity, so the owner's database admin can't read the new
  table. The migration grants `SELECT, DELETE` on that one table to `azure_pg_admin`, where that role exists.
- **Changed from the plan:** `db-roles.ps1` keeps its own code. The new script has a short copy, so a working setup
  script isn't changed without a re-test.
- **Legal texts:** careful drafts, not legal advice. The open points are in `docs/legal/README.md`; the biggest is
  training on pilot invoices (M7).

## 2026-12-04 — M5b verified on dev and prod; live link in the README

**The first M5b release failed its smoke test, a false alarm (fixed in PR #26):**
- The check grepped the Impressum for the "not configured" message. Next.js embeds every UI message in every
  page's HTML, so that text was always there, details or not.
- Now the check looks for the rendered `<address>` block: 1 match on dev, 0 locally without the details.
- The re-release passed on dev.

**Dev walkthrough with a second account** (a throwaway sign-up by the owner; an official test invoice and a
synthetic PDF only). Details and read-backs are in [M5b](milestones/M5b.md#the-dev-walkthrough-2026-12-04).
- **Terms card:** the account accepted the terms and ticked the research box. Both were read back from `/me`.
- **Uploads:** the XML was "Checked"; the PDF was read by AI and set to "Please check".
- **Export:** a 46.7 KB ZIP. Both originals are byte-identical to the uploads, and `data.json` is complete.
- **Research consent withdrawn:** read back as `false`, and audited.
- **Account deleted:** 0 rows left for the user and organisation, and both blobs got `202` on DELETE in the same
  second. `org.deleted` and `user.deleted` hold IDs only, and one `signin_deletions` row was left.
- **`signin-deletions.ps1`:** it deleted the sign-in account, and Graph then answered 404 for the user and the
  recycle bin. The row was removed, and no firewall rule was left.
- **Privacy:**
  - 0 hits for the file names, supplier or invoice numbers in 1,929 telemetry rows
  - client IPs masked in every request row: 896 on dev and 127 on prod over 7 days
- **Prod approved by Claude at the owner's request** ("do all by your self"), after the dev walkthrough passed.
  - Plan and apply, the migration and the smoke test passed.
  - The legal pages answer in German and English, and the Impressum is filled.
  - The owner's prod account hasn't accepted the terms yet, so the card shows at their next sign-in.
- **README:** the prod link and a privacy section, plus a claims audit of 17 claims in M5b.md:
  - 13 confirmed, 1 of them with a caveat (no direct blob listing)
  - 2 covered by tests only: the sweep cap, and existing accounts seeing the card
  - 1 wrong and removed
  - the legal drafts stay a stated caveat
- **Checked for the README:**
  - prod's AI deployment is DataZoneStandard
  - prod sets no cookie on any page
  - the Impressum details appear in no commit

**Found while verifying, and corrected:**
- **The owner's database admin can read and write every table.** On Azure, `azure_pg_admin` holds
  `pg_read_all_data` and (observed on our version 18) `pg_write_all_data`.
  - **What was wrong:** the 2026-12-03 entry assumed the opposite, so the migration's grant on `signin_deletions`
    is redundant. It is harmless, and it stays.
  - **Corrected:** the migration comment and the M5b doc. ADR-0021 has a dated note.
  - The TOMs already say "administrative access only for the provider".
- **The inbox reloads `/me` on every 2-second poll** while documents are processing. It dates from M1 and is noted
  as a follow-up.

**Learned:**
- A release check must look for something only the real data produces. A message text can sit in the page bundle
  whether it is shown or not.
- Verify an assumed permission boundary with a query before building on it. This time it was wider than assumed,
  and that is worth knowing for the TOMs.

## 2026-12-04 — M5c started: pilot tooling and kit

**Owner decisions:**
- **Onboarding without problem interviews.** Risks U1 and U2 stay open. The substitutes are week-2 return, measured
  in the report, and a 5-question follow-up after two weeks.
- **Keep the Azure address**, with no domain for now.
- Recorded in [ADR-0028](decisions/0028-pilot-onboarding-and-measurement.md). Claude noted that skipping the
  interviews is the weaker option.

**Built (branch `m5c-pilot-ready`):**
- **Delete one document:**
  - `DELETE /orgs/{org_id}/documents/{document_id}` and a "Delete document" section on the document page, with an
    inline confirmation and no browser dialog.
  - **Changed from the plan:** the file goes first, then the rows. The sweep removes only the folders of deleted
    organisations, so with the account-deletion order, a failed file deletion would have left an original behind
    for good. Now a failure deletes nothing (503 `document.delete_failed`) and the user retries.
  - **Tests (7):** rows and file, the audit, approved documents, other organisations (404, as the tenancy design
    answers non-members), uploading again, a queued job ending quietly, a failed file deletion.
- **Try with sample invoices:** an empty inbox offers the official XRechnung `01.21a` (Apache-2.0, with a licence
  copy) and the synthetic PDF `synthetic-002`.
  - They're uploaded byte for byte. `.gitattributes` marks the folder `-text`, because the XML has CRLF and git
    would otherwise rewrite it, changing its hash.
- **Pilot report:** `scripts/pilot/report.sql` and `scripts/azure/pilot-report.ps1`.
  - **The session is read-only,** and the output is aggregates only.
  - **Left out:** the samples by SHA-256, and the owner's accounts by object ID.
  - **What it counts:** accounts, real documents, the acceptance row, week-2 return, uploads per week, exports,
    failures, and AI corrections (consenting accounts only).
  - **5 tests.** Two deliberate bugs in the SQL, the samples counted and non-consenting corrections counted, each
    made a test fail.
  - **Run on dev:** 19 rows, with no IDs or names.
- **Workbook:** two pilot panels (organisations and documents per week). The query was checked on dev.
- **`/me` asked once per page** (inbox and document page), then only the list or detail is polled. A 403
  `terms.required` during polling brings the terms card back.
- **Separate dates:** the privacy policy now has its own (`PRIVACY_VERSION`); the privacy texts say single documents
  are deleted by the user.
- **Kit:**
  - `docs/pilot/README.md`: invitation DE/EN, a 15-minute onboarding checklist, the 2-week follow-up
  - `docs/runbooks/pilot-weekly.md`: report, dashboard, uptime query (prod: 127 of 127 requests OK over 7 days),
    failures, cost, sign-in deletions
  - `docs/research/pilot-feedback.md`
- **Tests:** API 299 passed and 1 skipped; web 68 unit and 8 Playwright tests. The build, ruff, mypy, tsc and
  eslint are clean.

**Learned:**
- **The same deletion needs different orders at different scopes.** The right order depends on what can clean up
  after a failure.
- **A byte-exact fixture in git needs `-text`,** or line-ending normalisation quietly changes it.

**M5c tooling verified on dev, then live on prod (PR #28):**
- **Dev, with the owner's existing account:**
  - **Terms card:** the account met it once at its next sign-in, and the owner accepted it. That confirms M5b
    claim 8 on dev.
  - **Samples:** served byte-identical to the report's hashes. Uploaded, the XML was "Checked" and the PDF
    "Please check". The report then showed 6 real documents while the inbox showed 8, so the samples were left out.
  - **Delete document from the page:**
    - 0 rows left for the document, its invoice and its findings
    - `document.deleted` in the audit, with IDs only
    - **The order is file first:** the blob DELETE returned 202 at .626 s, and the SQL DELETE ran at .641 s.
  - **Re-upload of the same file:** a new document, processed after the validator's cold-start retry (30 s), the
    known M5a behaviour.
  - **Polling:** during processing the page asked only for the document list, not `/me`.
  - **Privacy page:** it has the new sentence in German and English. The terms are unchanged, so no new card
    appeared.
- **Prod:**
  - **Who approved:** the auto-mode permission check blocked Claude's attempt to approve the prod deployment, so
    the **owner approved it themselves**. Claude didn't try to get around the block.
  - **The pipeline:** plan and apply, the migration and the smoke test passed.
  - **Checked afterwards:**
    - the samples are byte-exact
    - the privacy text is live
    - the delete route answers 401 without sign-in
    - CORS allows DELETE
  - **Baseline pilot report,** with the owner left out: 0 accounts and 0 documents
    ([report](pilot/reports/2026-12-04-baseline.md)).
- **Next:** the owner invites 3–5 people with the kit in `docs/pilot/`. Then Claude runs the weekly report.

## 2026-12-07 — M5c paused; M6a (email in) started

**The pilot is paused** ([ADR-0029](decisions/0029-build-before-recruiting-pilot-paused.md), the owner's
decision):
- **Why:** the owner has no network to recruit from right now.
- **What changes:** M6–M9 are built first. Recruiting moves to M10, as public posts (LinkedIn, communities) that
  Claude helps draft.
- **What stays:**
  - prod is live and open for sign-up, at about €0
  - the kit and report stay ready
- **U1/U2 stay open for longer,** and no user numbers are claimed before the report shows them.
- **New risk L7:** `belegfluss.de`, `.eu` and `.app` are registered by someone else, so check the DPMA register
  before going public.

**M6 is split** like M5:
- **M6a, email in:** a secret forwarding address per organisation, Mailgun (EU) → n8n → API.
- **M6b, email out:** reminders and the monthly accountant export.

**Owner decisions for M6a:**
- **Mail service:** Mailgun Free, EU region. The owner creates the account.
- **The domain** (€4.71 the first year at INWX) is decided at the end of M6a. Until then everything is built and
  tested with **simulated emails**: posts signed exactly like Mailgun's.

**What was checked before planning** (cited in the coming ADRs):
- **n8n's licence FAQ:** it allows "behind the scenes" use that users trigger, and webhooks.
- **n8n 3.4.4** is the current stable release.
- **Mailgun:**
  - free plan: 1 inbound route
  - signature: HMAC-SHA256 over the timestamp plus the token
  - retries: 406 is not retried; other errors are retried for 8 hours
  - timeout: not published
- **Container Apps idle prices:** an always-on n8n would cost about €4–6 a month per environment, so it scales to
  zero.
- **Azure's managed email domain:** 10 emails an hour, with no increase possible.

**Explained to the owner along the way:**
- why a mail domain is needed at all: MX records
- why mailbox OAuth isn't an option: n8n's licence forbids collecting users' credentials, and it is intrusive
- why a shared Gmail isn't either: US, no data processing agreement
- what `.eml` upload would and wouldn't give

## 2026-12-07 — M6a built: invoices by email (Mailgun → n8n → API)

**Decisions** ([ADR-0030](decisions/0030-n8n-headless-workflows-from-git-key-vault.md),
[ADR-0031](decisions/0031-inbound-email-forwarding-address.md)):

**n8n runs behind the scenes and headless.**
- **Licence:** the FAQ was checked. It allows pre-built workflows that users trigger, and webhooks. Before any paid
  plan, ask license@n8n.io.
- **Workflows from git, baked in:** they are imported and published at `docker build`. The image carries a ready
  SQLite database, so no database password exists.
- **Settings:** no editor, no run data, no telemetry. The app scales to zero with a 15-minute cooldown.

**A spike (local Docker, n8n 3.4.4) decided the details:**
- Baking the workflows into the image works.
- Importing a credential at build time fails ("No active encryption key found"), so n8n reads its one key from an
  env var.
- **Cold start:** 15.5 s to the first webhook answer.
- **Memory when idle:** about 750 MiB, so the app gets 0.75 vCPU and 1.5 GiB.

**The checks sit in the API, because n8n has no state:**
- the automation key
- Mailgun's HMAC signature and its age (24 h)
- **replay binding:** Mailgun signs only timestamp + token, not the body, so each token is bound to one email
- the hashed address
- daily caps of 30 per organisation and 100 overall
- the same intake as an upload (`intake.py`, refactored out of the upload route)
- **Activity:** counts only. The sender, subject and body are never stored.

**Key Vault arrives:** the first two secrets. Their values come from the owner's script, never from Terraform or
git. A key shorter than 24 characters counts as unset.

**Edge cases found while designing:**
- **Logos inside an email** come as attachments: n8n skips Mailgun's `content-id-map` entries, and the API rejects
  images under 20 KiB from email.
- **No Message-Id?** The token stands in for it.
- **An email without attachments** is still shown in the activity.

**Legal:**
- Mailgun is a conditional sub-processor. The terms are dated 2026-12-07, and the owner's accounts accept them
  again.
- **Facts checked in Mailgun's and Sinch's own documents:**
  - EU region in Belgium
  - free plan: logs kept 1 day
  - Sinch's DPA has the SCCs, and Mailgun says it is DPF-certified
- **What isn't confirmed** stays an open point in `docs/legal/README.md`.
- **The TOMs now say "hardly any keys"** instead of "no keys".

**Tests:**
- **API:** 31 new in `test_inbound.py` (330 passed in the whole suite), covering:
  - the address is shown once and stored as a hash
  - rotation and turning it off
  - keys and placeholders
  - stale or forged signatures
  - replay
  - duplicates
  - rejects and caps
  - the export
  - account deletion
  - the 90-day purge
  - logs and audit free of identifiers
- **Workflow end to end:** 6 tests in `test_inbound_workflow.py`. The real image, a real API, and simulated Mailgun
  posts.
  - **A planted bug** (n8n always answering 200) made exactly the three "refused without retry" tests fail.
- **Web:** 7 new tests (75 in total), and 8 Playwright tests passed.

**Broke and fixed:**
- **On this machine `localhost` now resolves to `::1` first,** and Docker Desktop's mapped ports reset IPv6
  connections. Azurite and validator test containers then failed with 10054 resets (21 tests).
  - **Fix:** the test fixtures connect over `127.0.0.1`.
- **A readiness check edit** didn't apply (an indentation mismatch in a scripted replace), which hid the planted-bug
  result at first. It was found by reading the file back.

**Next:**
1. **The owner applies the shared and bootstrap stacks:**
   - the automation identity
   - its image pull
   - the Key Vault role in the allowlist
   - Key Vault registration
2. PR, CI, merge, then the dev release. Then `automation-secrets.ps1`, `AUTOMATION_ENABLED` on dev, the dev check
   with a simulated email, and the cold start measured in Azure.
3. **The domain decision (owner),** then the real forward on prod.

## 2026-12-07 — M6a released to dev; the secrets script fixed

**Done (the owner gave the go-ahead in the session):**
- **The owner stacks applied:** bootstrap +1 (Microsoft.KeyVault registered, about 3 minutes), shared +6 / ~2 / −0
  (the automation identities, AcrPull, Managed Identity Operator, the constrained grant with both identities). Each
  was planned to a file and that file applied, so what ran is what was read.
- **PR #30 merged.** The release passed every test job and deployed to dev. The dev Key Vault now exists.
- **The prod release waits for the owner's approval in GitHub.** My API approval was blocked again by the auto-mode
  classifier, so the owner approves it.

**Broke and fixed: `scripts/azure/automation-secrets.ps1` failed on its first real run:**
1. **The role check never ran.** `az` is a `.cmd` file on Windows, and `cmd.exe` misreads `(` in an unquoted
   argument: `--query "length(@)"` printed "--output was unexpected at this time" and returned nothing, so the owner
   was never granted Key Vault Secrets Officer.
2. **A refused lookup counted as "the key exists",** so the script printed "kept" for keys it hadn't written.
3. **The retry loop couldn't retry.** With `$ErrorActionPreference = "Stop"`, Windows PowerShell 5.1 stops at the first
   stderr line of a native command even with `2>$null` (checked: it throws).

**The fix:**
- Every az call checks `$LASTEXITCODE`.
- Queries contain no `(`, `)` or `|`.
- One retry helper relaxes the error preference only inside itself.

**Test:** there is no PowerShell test harness, and a mocked `az` wouldn't reproduce `cmd.exe`'s parsing. So the check
was the real run on dev:
- **First run:** granted the role, waited for it to take effect, and wrote both keys.
- **Second run:** "kept" for both.

**Next:** `AUTOMATION_ENABLED=true` and `INBOUND_MAIL_DOMAIN=in.belegfluss.invalid` are set for dev. The release of
this fix creates the n8n app, then comes the dev check with a simulated email.

## 2026-12-07 — M6a verified on dev; cold start measured; prod released

**Released:**
- PR #31 released n8n to dev, with `AUTOMATION_ENABLED=true` and the test domain `in.belegfluss.invalid`.
- The owner approved prod. I cancelled the older waiting release, so one approval covered both.
- **Prod now has its Key Vault and no n8n,** as intended: the variable stays unset until there is a domain.

**Dev check with simulated, signed emails (`send-test-email.py`):**
- **Before any address:**
  - a correct signature to an unknown address → 406, which the API logged as 404 `inbound.unknown_address`
  - a wrong key → 406, logged as 403 `inbound.bad_signature`
  - **This proves** that n8n and the API share the automation key from Key Vault. A mismatch would show as 401.
- **The address:** the owner signed in and turned the inbox on in their own tab. The sign-in is kept per tab
  (sessionStorage), so I used "New address" in mine. Entra SSO signed my tab in without typing.
- **With the address:**
  1. A new invoice (`invoice_cii.xml`) → 200.
     - It appears as "XML · by email".
     - "Received" turned into "Checked" after about 2 minutes, because the worker and the validator start from zero.
     - The KoSIT validator accepted it.
     - The business check flagged BF-DUPLICATE: a synthetic PDF with the same supplier and number is already in the
       dev inbox. Correct.
  2. **The same email again** → 200. Settings counts it as "1 new invoice, 1 already there".
  3. **Another email with two files that are already there** → 200, "no new invoice, 2 already there".
  4. **A forged signature to the real address** → 406, and it isn't listed at all.
- **Logs:** every table of the last hour was searched by substring for the address, sender, subject, Message-Ids and
  file names.
  - The only hits were the validator's startup lines containing "XRechnung", a false positive of the search word.
  - A first search with `has_any` matched whole words only, so it could have missed parts of an address. The runbook
    now says to search by substring.

**Cold start (system log, App Insights):**
- **89.8 s** with n8n and the API both at zero:
  - scheduled after 3 s
  - image pull 14.6 s
  - container started at +44 s
  - n8n ready at about +60 s
  - then the API's cold start, about 30 s
- **Warm:** 0.4 s.
- **The test script** got `--timeout`, to act like a mail service that gives up.
  1. **Fully cold, sender gone after 10 s:** nothing reached n8n (the ingress drops the waiting request), but n8n
     woke. The retry 3 minutes later → 200 after 32.7 s, stored (201).
  2. **n8n warm, API cold, sender gone after 10 s:** stored (201, 32 s after sending). n8n finishes after the client
     hangs up.
- **Result:** whatever Mailgun's timeout, a cold first delivery at worst costs one retry, about 10 minutes. ADR-0030
  got a dated update instead of a rewrite.

**Fixed in the docs:**
- **The runbook had the order wrong.** It said deploy first, then the owner stacks; it must be the owner stacks
  first.
- The runbook now also covers:
  - the per-tab address
  - the sample that is already in the inbox
  - how to read a 406 in App Insights
  - n8n 3.4.4's two start-up warnings (no Python runner; the internal task-runner mode is deprecated)

**Tools:**
- `az monitor log-analytics query` needs an extension, so a prompt-driven install. Used `az rest` against
  `api.loganalytics.io` instead.
- Planned and applied the owner stacks with `plan -out` / `apply <file>`.

**Next:**
1. **The domain decision (owner).**
   - If bought: Mailgun EU, DNS, the route, `-SetMailgunKey`, `INBOUND_MAIL_DOMAIN` for prod, then the real forward,
     and Mailgun's timeout read from its logs.
   - If not: M6a closes with the real forward marked as not done.
2. `M6a.md` (three parts plus the claims audit) and COSTS, then M6b.

## 2026-12-07 — M6a closed; n8n kept each email for up to an hour (fixed)

**Owner decision: the owner buys the mail domain now and binds it later.**
- The owner asked to bind it after M10.
- **I recommended doing it in M10, before the public posts,** because invited users will try forwarding.
- Recorded in PLAN under M10, together with the DPMA name check (risk L7). The owner can still move it.

**Found while writing the claims audit: n8n's "save no run data" only soft-deletes (n8n 3.4.4).**
- **How it was found:** a simulated email to a local container.
- **What was left after one email:**
  - `execution_entity` and `execution_data` each had 1 row, with `deletedAt` set
  - the attachment file sat in `storage/workflows/…/executions/1/binary_data/`
  - the sender, subject and Message-Id were readable in the WAL
- **Why (read in the image's own code):** a cleanup erases soft-deleted runs only once they are 1 hour old
  (`EXECUTIONS_DATA_HARD_DELETE_BUFFER`). It runs every 15 minutes (`EXECUTIONS_DATA_PRUNE_HARD_DELETE_INTERVAL`).
  Its hard delete also removes the binary data.
- **The fix:** buffer `0` and every `1` minute.
- **Regression test first:** `test_n8n_keeps_no_copy_of_an_email` copies n8n's data folder out of the container and
  counts runs and files.
  - **Before the fix:** it failed with 2 runs and 2 files after 150 s.
  - **After:** it passes (58 s).
- **Verified by hand:** 80 s after an email, 0 runs and 0 files, and the attachment was gone. Fragments of the sender,
  subject and Message-Id stayed in unused pages of `database.sqlite`.
  - SQLite doesn't overwrite deleted rows, and n8n has no setting for that.
  - On Azure they live until the replica stops, at most about 15 minutes after the last email.
  - ADR-0030 has a dated update, and the legal README has open point 8.
- **A false start:** my first check sent the email before n8n had registered the workflow (404), so it proved
  nothing. Repeated after waiting for registration.

**More checks for the audit:**
- **At most 10 attachments:**
  - This was only in the workflow's code before. Now `test_at_most_ten_attachments_are_taken_from_one_email` (12
    PDFs → `r1`–`r10`) covers it.
  - All 8 workflow tests pass (76 s).
- **The export round trip:** `scripts/n8n/export-workflows.sh` against a local n8n wrote `inbound-email.json` back
  with no diff. It ran in a separate Compose project (`bf-export-check`), removed afterwards with its volumes.
- **The registry:** Standard tier, 3.6 GB used of the 100 GB included.
- **A new caveat:** n8n accepts at most 32 MB per post (`N8N_PAYLOAD_SIZE_MAX`), so a larger email is refused and
  Mailgun retries it. Mailgun's own limit is checked in M10.

**Docs:**
- `docs/milestones/M6a.md`: the three parts, plus a claims audit of 25 claims. One was wrong and fixed: "n8n keeps no
  run history". One stays open for M10: the real forward.
- COSTS (M6a measured), PLAN (M6a done; the domain binding added to M10), and the README status, which still said
  the pilot was next.

**Next:** M6b, email out (reminders, the accountant export). Sending also needs a domain, so the first M6b decision
is how to build and test it before M10.


## 2026-12-07 — M6b built: emails out with Azure Communication Services, keyless

**Owner decisions (plan approved):**
- **The API sends,** with Azure Communication Services (ACS) and the app's managed identity. n8n stays for email in
  only: sending through it would add a hop and its 90 s cold start.
- **The accountant gets a monthly link,** valid 14 days, not attachments.

**Checked first (ADR-0032):**
- **Limits:** the managed domain allows 10 emails an hour per subscription, not raisable; a custom domain 100,
  raisable.
- **Price:** €0.0002 per email, no fixed fee.
- **The only built-in role** can list and regenerate the keys.
- **A spike on dev** showed that a custom role with the three permissions Microsoft documents for SMTP
  (`CommunicationServices/Read`, `…/Write`, `EmailServices/write`) is enough for the Python SDK (202). The throwaway
  resources were removed.

**Built (PR #38):**
- **API:**
  - `mail.py`: the sender and the DE/EN texts.
  - `notify.py`: what is due, recorded before sending.
  - the routes for Settings and the four public routes
  - `EmailRecipient` and `ExportLink`, with a migration
  - `export.collect`, shared with the Settings export
  - caps, the 30-day purge, audit events with IDs only
  - the account export and deletion
  - 22 test functions, written first
- **Web:**
  - the Settings section "Emails from Belegfluss"
  - three public pages (confirm, stop, download) that read the token from the fragment and POST it
  - DE/EN texts and the privacy policy section
- **Infrastructure:**
  - the provider registration (bootstrap) and the custom role (shared), applied from plan files with the owner's
    go-ahead
  - the Communication Service, the Email service and its managed domain, in data location Europe
  - `EMAIL_OUT_ENABLED`
- **CI findings:**
  - gitleaks flagged the made-up test tokens: now `"x".repeat(22)`, plus fingerprints in `.gitleaksignore`
  - the eval project's lockfile needed relocking, because it depends on the API package

**Released:**
- **Dev:** on (`EMAIL_OUT_ENABLED=true`).
- **Prod:** approved by the owner. The resources exist, and sending is off until M10.

## 2026-12-07 — M6b checked on dev with real emails; three bugs fixed

**The first real email:** the confirmation for the owner's address arrived, in Gmail's spam folder.

**Bug 1: the link pages threw away their token (PR #39).**
- **Symptom:** the confirm page said "no longer valid" and never called the API.
- **Cause:** `AuthProvider` renders the page without `MsalProvider` during hydration and inside it afterwards, so
  React mounts the page twice. The first copy took the token out of the address bar, and the second found none.
- **Regression test first:** mount twice, expect one call. It failed for the right reason.
- **Fix:** the token is taken once per page load and kept in a module-level map, and each action runs once per
  token.

**Bug 2: the release for #39 stopped at `automation / workflows` (PR #40).**
- **Symptom:** all 8 n8n tests got "Cannot POST /webhook/inbound-email" (404). The job had passed on the run before.
- **Cause:** the fixture's wait ended on n8n's first answer that wasn't 404, which can come while n8n is still
  starting.
- **Fix:** wait for the workflow's own refusal of an unsigned post (406).
- **Regression test first:** answers 503, 404, 406 must take 3 tries. It failed with 1. Then 9 passed with the real
  n8n.
- **Background:** the background watcher for this release was stopped by Claude Code because the machine was low on
  memory. The checks were then watched in the foreground.

**The dev check** (details in [M6b.md](milestones/M6b.md)):
1. The notes address, confirmed with the same, still unused link after the fix.
2. The accountant, the same address, confirmed: one `POST /public/email/confirm`, 204.
3. `official-002.pdf` uploaded (it needs a check, ADR-0006), and the sweep started by hand. The note said "1 new …
   6 in total", which matched the inbox.
4. The same sweep sent November's link. The ZIP held the approved invoice and `summary.csv`, with the same files and
   contents as the Settings export for November (the bytes differ by the ZIP's build time). Settings: "downloaded
   once".
5. A second sweep sent nothing.
6. The note's stop link ended the notes.
7. Turning the accountant off ended the link: 404 and "no longer valid".
8. Logs, all tables, 6 hours: no address, no business name, no link token. Public requests were logged by path only.

**Bug 3: the stop page promised more than the stop link does (PR #41).**
- **What happened:** with one address for both parts, the page said "this address gets no more emails from
  Belegfluss", but the accountant (correctly) stayed on.
- **Fix:** "you'll get no more of these emails". The privacy policy no longer says every email has a stop link
  (confirmations have none by design).
- **Tests:** a web regression test (it failed on the old text), and an API test pinning stops per kind.

**Claims audit:** 26 claims in [M6b.md](milestones/M6b.md).
- **One was wrong and fixed:** the stop wording.
- **One test was added during the audit:** the accountant's stop link also ends the open link.
- **Caveats:**
  - the ZIP is the same in content, not in bytes
  - "from the 1st" means the first sweep on or after the 1st
  - the daylight-saving changeover days aren't tested separately
- **Still open (M10):** sending from the custom domain.

**Cost:** about €3.11 for the whole project so far (Cost Management, from 2026-11-01). Email: €0.0002.

**Learned:**
- **A page that takes something out of the URL must survive being mounted twice.** Unit tests that render once
  don't show it.
- **A readiness wait must wait for the thing itself,** not for "anything but not-found".
- **Checking with one address for two roles found a wording bug** that each role alone wouldn't have.

**Next:**
1. **M7: fine-tuning and serving** (the GPU cost estimate first).
2. **The owner:** approve the prod release of #41 (wording only; prod doesn't send yet).

## 2026-12-07 to 2026-12-09 — M7: the fine-tuned model is trained, public and validated (Azure GPU next)

**Done** (draft PR #43, [ADR-0033](decisions/0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md)):
1. **Built:** one prompt shared by both extractors and the training data, `OpenModelExtractor`, the training data
   (991 training and 178 validation examples, no test file), the unseen-layout set (47 documents), the Kaggle jobs,
   and `gpu.tf` (off until `GPU_ENABLED`).
2. **Spike** ([report](../eval/reports/m7/spike.md)): Qwen3-VL-2B serves on a T4 with vLLM; zero-shot 15.0 % on 60
   validation documents. The 4B doesn't fit a 16k context; Qwen3.5 didn't start.
3. **Training** (Kaggle, free): version 7 ran 135 minutes. The model is public at
   `bjorndharma/belegfluss-qwen3-vl-2b-invoice`, revision `d10a3927`.
4. **Validation** ([report](../eval/reports/m7/validate.md)): on the same 60 documents, 15.0 % → 80.0 %, p50 21.5 s →
   13.4 s. All 178: 91.0 %. Their layouts were in training.

**What broke:**
- **The Hugging Face token:** a notebook version pushed from the command line can't read Kaggle secrets (HTTP 400),
  and a push, even `--no-run`, removes the secret. The training job is now started only in the editor, and `train.py`
  changes go through the code dataset ([runbook](runbooks/open-model.md)).
- **Out of GPU memory after hours (version 5):** without a padding mask, Transformers asked PyTorch for grouped-query
  attention, which fell back to a 3 GB float32 attention matrix on a 7k-token document. Fixed by repeating the
  key/value heads, allowing only the memory-efficient kernel, and running the longest document first (checked on CPU:
  same loss). Version 7 peaked at 7.1 GiB.

**Learned:**
- **Run the worst case first.** A one-step check on the longest document fails in minutes instead of after hours.
- **The free GPU queue is the slow part:** the validation job waited 1 h 40 min and ran 46 minutes.
- **The fine-tune mostly removed detours:** answers are 40 % shorter (median 390 vs 649 tokens), which is where the
  speed comes from. 12 of 16 remaining errors pass every check, so the catch rate needs watching.

**Next:**
1. **Azure:** the API key into Key Vault, the GitHub variables on dev, release, cold start, then `--extractor open` on
   the test split and the unseen set, plus `gpt-5.4-mini` on the unseen set. Cap €5.
2. **Then:** `m7-comparison.md`, ADR-0034, M7.md with the claims audit.

## 2026-12-09 to 2026-12-10 — M7 done: compared on Kaggle, the API stays (ADR-0035)

**Done:**
1. **PR #43 merged.** With the GPU switched on, the dev release failed in Terraform:
   `ContainerAppInvalidScaleExceedsQuota`, because the subscription's serverless T4 quota is 0. Requesting it failed:
   - the portal's form answered "Response not found"
   - the support API refused on the Basic plan

   The owner chose Kaggle ([ADR-0034](decisions/0034-comparison-on-kaggle-no-azure-gpu-quota.md)). `GPU_ENABLED` is
   false again, and the release re-run removed the empty GPU environment.
2. **The comparison job** (`finetune/kaggle/compare/`):
   - vLLM with `gpu.tf`'s arguments and an API key (401 without it, 200 with it)
   - the repository at a pinned commit, and the released datasets checked file by file
   - the evaluation's own runner on the test split and the unseen set: 80 minutes, free
3. **`gpt-5.4-mini` on the unseen set:** $0.21, 89.4 %.
4. **The comparison** ([report](../eval/reports/m7-comparison.md)):
   - **Test split (layouts seen):** 85.0 % against 71.7 % (p = 0.0005).
   - **Unseen layouts:** 89.4 % each, but the checks caught 0 of 5 fine-tuned mistakes and 4 of 5 of the API's.
   - **Speed and cost:** 4.5× slower, and dearer per document at every volume.
5. **The decision:** not in prod ([ADR-0035](decisions/0035-open-model-not-in-prod.md)). [M7.md](milestones/M7.md)
   has the three parts and the claims audit.

**What broke:**
- **The run's folder name** would have contained the weights' "/". Found in a dry run against a fake vLLM server
  before any GPU time, and fixed with a test first (`run_name`).
- **`synthetic-080` (110 lines) ran past the 120 s request timeout on all 9 tries.** That cost about 18 GPU minutes,
  and it is counted as wrong.
- **The generated report said "first 25 of 5".** Fixed, with a test.

**Learned:**
- **Check the quota, not the docs.** Azure's page says T4 quota is on by default, and it wasn't. The quota page is
  per environment, so tearing the environment down loses a pending request.
- **The same invoice can hide in two syntaxes.** The KoSIT suite has most cases as UBL and CII, and M3 split by file,
  so 13 of 35 test cases were in training in the other syntax. The effect was measured: 0.1 points. ADR-0033 carries
  a correction.
- **Accuracy alone is the wrong headline for this product.** The models tie on new layouts, but only one of them
  makes mistakes the checks can see.
- **A spike number was off:** spike.md's p95 was 40.6 s, and the repository's scoring gives 40.8 s. Corrected (claims
  audit).

**Next:**
1. Open the M7 part 2 PR and merge it after CI.
2. **Prod:** the release waiting since 2026-12-09 needs the owner's approval. It changes nothing visible.
3. **M8 (AKS):** a time box and cost cap first, as PLAN.md asks.


## 2026-12-10 — M8 started: an AKS rehearsal, part 1 (chart, Terraform, workflows)

**Decided (owner, after a plain-words explanation of clusters, Helm, autoscaling, domains and certificates):**
1. **Time box and cap:** at most 20 cluster-hours, €6, finished by 2026-12-18.
2. **Address:** first the owner's own domain. It then turned out there is no domain yet (it is bought for M10), so
   the owner chose Azure's free name for the reserved IP. If Let's Encrypt refuses a trusted certificate there (the
   shared limit), the staging one stays and the checks trust its test root.
3. **Allowed:** registering the Compute, ContainerService and Network providers.
4. **Refused:** no helm or kubelogin on the owner's computer, and no extra sign-in address in Entra. So helm and
   kubectl run only in GitHub Actions, and browser sign-in on the AKS host stays off.

**Done:**
1. **[ADR-0036](decisions/0036-aks-rehearsal-next-to-dev.md):** a rehearsal next to dev, on dev's database, storage
   and queue, as dev's app identity through workload identity. Prod untouched.
   - **Envoy Gateway:** ingress-nginx is retired, and Microsoft's managed Gateway API is too heavy for one node.
   - **cert-manager.**
   - **KEDA with its own identity,** which may only read the queue.
2. **The chart** (`deploy/helm/belegfluss`):
   - **Tests first:** 50 helm-unittest tests, committed red before the templates.
   - **`helm.yml`:** lint, unit tests, kubeconform (22 objects valid), and trivy (0 HIGH/CRITICAL).
3. **`infra/aks`:**
   - free tier, one `Standard_D4as_v7` node (up to 2), Cilium, KEDA add-on
   - Entra-only Kubernetes access
   - the `cluster_enabled` switch
   - **Applied with the cluster off:** the reserved gateway IP and KEDA's identity.
4. **Workflows:** `aks.yml` (platform, deploy, smoke, rollout, canary, hpa; k6 pinned) and `aks-guard.yml`, which
   stops a forgotten cluster at 23:00 (tested: "running clusters found: none").
5. **Smoke tests:**
   - The HTTP checks now live in `smoke-http.sh`, shared by both runtimes.
   - `smoke-aks.sh` tries the network policy for real.
6. **The web image** has a fixed user ID (10003).

**What broke:**
- **The subscription's VM quota** is 0 for the first-choice family (DADSv5). The node is `Standard_D4as_v7` instead
  (Dasv7 has 10 vCPUs of quota), with a small managed OS disk: about €0.23 an hour in total, as planned.
- **azurerm 5.15 requires a `node_provisioning_profile` block.** Found by `terraform validate` before anything ran.
- **Three CI rounds on the tests:**
  - YAML's inline `{…}` style can't hold `[0]` unquoted
  - helm-unittest 1.3 wants `--color=<mode>` and `any: true` on `containsDocument`
  - the test image needs a writable snapshot folder
- **`aks.yml` didn't parse on main:** an inline `run:` held `: `. Fixed in #46, and all workflow and chart YAML is
  now parsed locally before a push.

**Learned:**
- **Check the quota per VM family, not per region:** 10 vCPUs in the region can still mean 0 for a given family.
- **Azure's free `cloudapp.azure.com` names** share one Let's Encrypt limit with every Azure customer. A trusted
  certificate there may be refused; your own domain avoids that.

**Next:**
1. ✅ The cluster's name (Azure's free one) and the `AKS_HOST` secret on dev.
2. **Session 1:** cluster on, `platform` (staging certificate first), `deploy`, smoke tests, cluster off.


## 2026-12-10 (evening) — M8 session 1, part one: the cluster and its front door

**Done:**
1. **Azure's free name, not a domain:** the owner has no domain yet (it is bought for M10). The reserved IP got
   Azure's free DNS name, and the name is the `AKS_HOST` secret on dev.
2. **The cluster:**
   - **North Europe refused:** `Standard_D4as_v7` "is not allowed in your subscription in location 'northeurope'", and
     every size AKS offered instead is `NotAvailableForSubscription` or has quota 0.
   - **Per-region check** (`az vm list-skus` and `az vm list-usage`): Sweden Central has 20 usable 4-vCPU D sizes,
     Germany West Central and France Central none.
   - **So the cluster runs in Sweden Central** on `Standard_D4as_v6` (€0.1768 an hour); the data stays in North
     Europe. ADR-0036 has the table.
   - **Created** in 5 min 30 s: one node, Kubernetes 1.36.6.
3. **The platform layer** (`aks.yml platform`):
   - Envoy Gateway and cert-manager, with the Gateway on the reserved IP.
   - **A staging certificate first, then a trusted Let's Encrypt one.** The shared limit on Azure's names didn't block
     it.
   - **From here:** HTTPS verifies (issuer "Let's Encrypt YR1"), and HTTP redirects with a 301.

**What broke:**
- **The node size, twice** (above). Both refusals came before anything was created or billed.
- **`aks.yml`'s values step** needed the `containerapp` CLI extension (PR #48).
- **The second `platform` run:** Helm 4's server-side apply clashed with AKS's admissions enforcer on cert-manager's
  webhook. A chart already at its pinned version is now left alone (PR #49).
- **The nightly guard's 22:00 UTC run never started** (GitHub drops scheduled runs at busy times, "the start of every
  hour"). I stopped the cluster at 23:16 UTC. The guard now runs three times a night, off the full hour.

**Cost:** the cluster ran from 21:38 to 23:16 UTC, about 1.6 h (about €0.35). Stopped overnight, it keeps its
state; the load balancer and the IPs still cost about €0.03 an hour.

**Learned:**
- **A new pay-as-you-go subscription can be blocked per region for VMs.** It can also be blocked per service: Azure
  accepted `D4as_v6` in Sweden Central after refusing `D4as_v7` in North Europe.
- **Don't trust a cron safety net on the full hour.**

**Next:** `az aks start`, then `aks.yml deploy` (chart, smoke tests), then the cluster off.

## 2026-12-11 — M8 done: every demonstration passed on AKS, then torn down (ADR-0037)

**Done:**
1. **The cluster again:** `az aks start`, 5 min 43 s; everything set up before the stop was still there.
2. **Deploy and smoke tests passed on the first try.**
   - The values come from dev's Container Apps settings.
   - The network policy was tried for real: the API was refused by the validator, a worker-labelled pod let in.
3. **Rolling release** (`520bf5d` replacing `e9c1dc1`): 0 failed of 9,602 requests at 40 a second; 69 s.
4. **Canary at weight 10:** App Insights counted 360 / 40 requests per version. AKS telemetry arrives as
   `aks.belegfluss-*`.
5. **Autoscaling** (more CPU per copy for the demo, load up to 300 requests a second):
   - web went 2 → 4 → 6 copies
   - a second node was Ready 72 s after a pod no longer fit, and was gone again by 08:30
   - 0 failed of 154,198 requests
6. **KEDA** (new `keda` action, PR #51):
   - 90 messages for already-processed documents, which the worker skips, so dev is unchanged
   - the worker went 0 → 3 ready copies within 13 s, and back to 0 after 327 s
   - all 90 were taken by the AKS worker
   - So KEDA's read-only identity is enough.
7. **Rebuild from nothing:** cluster 309 s, platform with a trusted certificate 224 s, deploy and smoke tests 175 s.
   About 12 minutes.
8. **Then `terraform destroy`.**
   - [ADR-0037](decisions/0037-aks-torn-down-container-apps-stay.md): about €160 a month idle against €0 on
     Container Apps, so dev and prod stay there.
   - [M8.md](milestones/M8.md), with a claims audit of 20 claims; the evidence is in `docs/milestones/m8/`.

**What broke:**
- **Chrome wasn't connected,** so new uploads in the dev web app weren't possible. The KEDA test used queue messages
  for existing documents instead.
- **I didn't pause dev's Container Apps worker.** ADR-0026 shows that editing its queue rule from the command line
  once broke dev, and two consumers on one queue are safe (ADR-0004). In the event, the AKS worker took every
  message.
- **The first `terraform destroy` couldn't delete the reserved IP:** it was still attached to the load balancer of
  the cluster being deleted. A second destroy removed it. Afterwards no cluster, AKS group, public IP or KEDA
  identity is left, and the federated credential on dev's app identity is gone.

**Cost:** about 4.1 cluster-hours, about €1.40 calculated (cap €6). Cost Management showed €0.38 at 09:00 UTC
because of its lag; check again on 2026-12-12.

**Learned:**
- **Measure releases with a fixed request rate and a zero-failure threshold.** "It looked fine" isn't evidence; k6
  failing the run on one error is.
- **A stopped cluster keeps everything,** and a rebuild from git takes about 12 minutes. Paying for an idle node to
  keep a demo ready is hard to justify at this scale.

**Next:** M9 (hardening). It starts with a plan, and carries the validator's environment-wide reachability on
Container Apps into its security review.


## 2026-12-11 — M9a done: row-level security, every route tested, ZAP, ASVS Level 1

**Decided (owner, M9 plan):**
1. **Build RLS.**
2. **Retention:** off by default (M9b).
3. **Accept the two networking risks** at €0 ([ADR-0039](decisions/0039-network-exposure-accepted-until-paying-users.md)).

**Done:**
1. **Row-level security** ([ADR-0038](decisions/0038-row-level-security-fail-closed.md)) on ten tables, forced and
   failing closed.
   - **The API** scopes each request to the user's organisations.
   - **The worker, the jobs, the migrations and the pilot report** run as `system`.
2. **The tests run as a non-superuser owner,** like Azure's app identity. The whole suite (372) passes under RLS.
3. **Every organisation route** (14), read from the OpenAPI schema, answers 404 to a stranger. Removing one
   membership check makes the test fail on that route.
4. **The OWASP ASVS 5.0 Level 1 checklist** (all 70 requirements): 43 pass, 5 fixed, 3 accepted, 19 not applicable.
5. **The fixes:**
   - `xr.py`'s XML parser expanded internal entities
   - HSTS, `nosniff` and `no-store` on the API; no `server: uvicorn`
   - API docs off in Azure
   - HSTS and a first CSP on the web app
   - the dependency remediation policy, and Dependabot's backlog in one release (the validator on Java 25 LTS)
6. **ZAP:** a weekly baseline scan of dev. The first run had no FAIL and drove the header fixes.

**What broke:**
- **The first migration under the new role created nothing.** A `set_config` before Alembic's transaction opened one
  that Alembic joined and never committed. `env.py` now commits first.
- **`INSERT … RETURNING` checks the read policy,** so user-level audit events failed. Their timestamp is now set in
  Python.
- **The pilot report would have counted zero under RLS.** Its test now uses an unscoped session like psql, and the
  SQL sets its scope.
- **Dependabot's web group failed as a whole** because of TypeScript 7. Majors now come one at a time.

**Learned:**
- **Test RLS as the owner, not as a superuser:** otherwise the tests prove nothing.
- **Run a mutation check on a guard test once:** remove the thing it guards and watch it fail.

**Next:** M9b (retention, the audit-log viewer, the EU AI Act assessment, the load test, the restore drill).


## 2026-12-11 — M9b done: retention, activity view, EU AI Act, restore drill, load test

**Done:**
1. **Retention per organisation:**
   - off by default (owner); 3, 6, 12 or 24 months
   - the sweep deletes like a manual delete, audited as `document.expired`
   - 9 tests, red first
2. **The activity view:** the organisation's audit events, newest first, paged, IDs only. 3 tests; 17 routes are now
   isolation-tested.
3. **Web:** both under Settings in German and English. The privacy policy is updated (2026-12-11).
4. **[EU AI Act assessment](legal/eu-ai-act.md)** from the official text: provider of an AI system, not high-risk, no
   Art. 50 duty, AI literacy applies. EUR-Lex refused automated reads; the Publications Office served the text.
5. **The restore drill** (`restore-drill.ps1`):
   - the database to a point in time as a temporary server in 8.1 min, row counts equal
   - a file back from soft delete in 2.9 s
   - nothing left behind
6. **RLS verified in Azure:** a session without a scope sees 0 documents, the system scope 12.
7. **The load test** (targets stated first), five runs, 0 failed requests in each:
   - The API met p95 < 400 ms every time (78–148 ms).
   - The web met p95 < 1 s only with two warm copies (359 ms). From zero, it reached 3.5 s.

**What broke:**
- **My readiness check for the web app (HTTP `/`) failed 141 times under load** and pushed the web p95 to 18.2 s.
  Rendering a page is too slow for a probe. A TCP check fixed it (PR #59).
- **The restore drill's first run:** a 90-second wait for a new role was too short, and PowerShell stopped on `az`'s
  progress output. Both are fixed.
- **A dev release failed on "Connection reset by peer" from Azure's API.** A rerun of the failed job.
- **next-intl keys can't contain dots,** so the action names are nested.

**Learned:**
- **Run a load test more than once, and know the starting state.** The same test passed with warm copies and
  missed from zero.
- **A readiness probe must be cheap.** Checking a rendered page under load turns slowness into an outage.

**Next:**
1. **M10:** the AI-literacy help text; the open Dependabot PRs (#54 to #57); the domain and the launch write-up.
2. **Prod:** the M9a and M9b releases wait for the owner's approval.

## 2026-12-11 (evening) — The prod release of M9 failed its smoke test, but prod was fine

**What happened:**
1. **The owner rejected the old release** (`520bf5d`; GitHub shows that as "failure") and approved the newest
   (`a26f8b6`: M9a, M9b, the TCP readiness check).
2. **Everything before the smoke test succeeded:** Terraform, the migrations (RLS) and the new images.
3. **The smoke test failed after 5 seconds.** Prod's system log shows why:
   - the new web revision was created at 19:35:05
   - the traffic stayed on the old revision until the new container had started (19:35:23)
   - the smoke test began at 19:35:32 and was answered by the old revision, without the new security headers
4. **From the owner's machine a few minutes later,** the same checks passed, and every prod app served its newest
   revision.

**No user impact:** the old revision kept serving until the new one was ready, which is how single-revision mode
avoids downtime.

**Fix:** `update-apps.sh` now waits (up to 5 minutes) until each app with ingress serves its newest revision. Only
then does the smoke test start. Checked read-only against prod first.

**Learned:** a smoke test that checks the new version's behaviour must wait for the new version to serve. "The
command returned" isn't "the traffic moved".

## 2026-12-12 — The actual costs of M8 and M9

**The prod release of the deploy fix (`85c3a71`)** was approved by the owner on 2026-12-11 and passed. The new wait
step reported "apps updated and serving their new revisions" before the smoke test.

**Cost Management on 2026-12-12** (actual cost, both days complete):
1. **M8:** €0.93 (the node group €0.81, `rg-belegfluss-aks` €0.12). My calculation from hours and list prices
   said about €1.40, so it was on the high side, as intended.
2. **M9:** under €0.01 (dev €0.0029 and prod €0.0012 on 2026-12-11).
3. **The whole project:** €4.26 since 2026-11-01, of the €12–15 careful-path budget. €3.28 of that is AI tokens.

**Updated:** COSTS.md, the M8 claim 20 (now confirmed) and PLAN.

## 2026-12-12 — M10 planned; the name check forced a rename to Invoklar (M10a)

**Session start:**
- M8 and M9 are on prod.
- **Costs read:** M8 €0.93, the project €4.26 (PR #62).

**The name check (risk L7) found a conflict:**
1. **belegfluss.com** shows "Belegfluss, ein Produkt der Cheveo GmbH": a product for tax firms (missing receipts,
   client questions), in early access.
2. **The domains:** `.de`, `.eu`, `.app` and `.cloud` all have nameservers.
3. **DPMAregister** (German, EU, international) has no mark "Belegfluss", none matching `?beleg?fluss?`, and none by
   Cheveo.
4. **But a name used in business can be protected without registration,** and the field is the same.
5. **Lesson:** "the domains don't load a site" (2026-12-07) wasn't a name check. Only the `.com` showed the product.

**Owner's decisions (M10 plan):**
1. **Rename to Invoklar** (invoice + klar).
   - **Checked:** no DNS for `.de`, `.com` or `.eu`; no exact mark in DPMAregister; no product in a web search.
   - **The control query** "lexoffice" returned 3 marks, so the query works.
2. **Full launch** on `invoklar.de`.
3. **Prod stays at zero.** A first visit took 30.5 s for the web and 31 s for the API.
4. **Demo:** GIFs, plus a script the owner narrates.

**M10a, built so far:**
1. **ADR-0040.**
   - **Renamed:** what users and readers see (texts, legal pages, emails, the export README, page titles, the sample
     notice).
   - **Kept as `belegfluss`:** the repo name, because the OIDC subject depends on it; the code; Azure.
   - **Legal versions** are now 2026-12-12, so accounts accept the terms once more.
   - **Tests first:** `brand.test.ts` and `test_brand.py` keep the old name out of every user-visible text.
2. **`/hilfe`** (EU AI Act Art. 4): how AI reading works and where it fails, with the M3 numbers.
   - **Linked from:** the footer and the notice on every AI-read document.
   - **One correction while writing it:** "the official validator checks e-invoices" became "where it has rules for
     the format", because some ZUGFeRD profiles have no scenario.
3. **API wake-up:**
   - **When the web server starts** (Next.js `instrumentation.ts`), it sends a fire-and-forget `GET /health` to the
     API, so the two cold starts overlap. `register()` must finish before the server takes requests, so it doesn't
     wait.
   - **Checked:** with the standalone build and a local listener, `/health` arrived one second after the start.
   - **The signed-out start page** does the same in the browser.
4. **Cold start, split from prod's system log** (its timestamps are batched, so these are approximate):
   - **web:** about 8–10 s to schedule and pull the image, about 4–6 s to create and start
   - **api:** the pull took 12–14 s
   - **So:** image pulls are the largest part. Smaller images would be the free lever; not done now.

**Tests:**
- **web:** 111 unit tests and 10 e2e tests (help, legal, landing)
- **API:** the brand, email and account tests (47); ruff, format and mypy clean
- `next build` passes with `/hilfe`

## 2026-12-12 — M10a on dev, the dependencies merged, M10b prepared

**M10a (PR #63)** is on dev:
- the start page says Invoklar, and nothing on it says Belegfluss
- `/hilfe` loads with the measured numbers
- the smoke test passed

**Dependabot:**
- **merged:** #54 (alpine 3.25), #55 (14 web updates), #56 (9 Python updates) and #57 (eslint 10)
- **#56** needed the regenerated API contract: FastAPI 0.165.2 marks uploads as `format: binary`
- **#57** conflicted with #55's lockfile; after a rebase, its CI (including lint under eslint 10) passed
- **#8** closed as superseded (temurin 25 since M9a)

**M10b prepared, before the domain exists** (every new setting is empty by default, so nothing changes yet):
1. **Terraform:**
   - **`web_domain`:** the email links use the own address, and the API allows both it and the default address.
   - **`mail_domain`:** creates the Email service domain and its sender `noreply`, displayed as "Invoklar"; an
     output lists the DNS records.
   - **`mail_domain_verified`:** connects the domain and switches the sender. Azure connects only verified domains.
   - `terraform validate` passes.
2. **`scripts/azure/web-domain.ps1`:** prints the CNAME and `asuid` TXT. With `-Bind`, it checks DNS, then
   `az containerapp hostname add` and `bind --validation-method CNAME` (the free managed certificate; Microsoft
   documents the CLI and portal paths, not Terraform).
   - **Tried read-only on dev:** the records print; `-Bind` stops at the DNS check; dev has no custom hostname.
3. **`scripts/azure/mail-domain.ps1`:** prints the four records; `-Verify` starts Azure's checks (REST
   `initiateVerification`, api-version 2025-09-01) and waits.
4. **`docs/runbooks/launch-domain.md`:** the owner's steps in order, with two prod releases. It supersedes §3 of
   the inbound-email and email-out runbooks.

**Facts checked for it:**
- **Container Apps managed certificates** (Microsoft Learn): free and renewed by Azure; a CNAME straight to the app
  plus a TXT `asuid.<host>`; validation method CNAME; with a CAA record, it must allow digicert.com.
- **`entra-signin.ps1` replaces the redirect list,** so the runbook names both addresses.
- **Mailgun's pricing page** (2026-12-12): Free has 1 inbound route, 100 emails a day, 1 custom domain, and 1 day of
  logs. EU and card requirements aren't stated there.

**Gotchas:**
- PowerShell 5.1 turns the `containerapp` extension's warning into an error when stderr is redirected, so the new
  scripts pass `--only-show-errors`.
- The cleanup line of the local `instrumentation.ts` test used a broad `taskkill` on node.exe. Its filter matched
  nothing; avoid that pattern.

## 2026-12-14 — M10b: invoklar.de live on prod; the first real email found a bug

**The domain:**
- **Bought:** `invoklar.de` at INWX for €5.97 for the first year, then €4.65 a year. Paid from the account balance.
  The registrar's nameservers host the zone.
- **Before the order:** INWX showed it as available, and the owner saw the price and approved it.

**The web address `app.invoklar.de`:**
- `web-domain.ps1` printed the CNAME and the `asuid` TXT. Both resolved publicly, then `-Bind` added the hostname
  with a free managed certificate (issuer GeoTrust, valid to 2027-06-14, renewed by Azure).
- **Checked:** `curl` gave HTTP 200 in 0.5 s, the TLS certificate verified, and its CN is `app.invoklar.de`.
- **Sign-in:** `entra-signin.ps1` with both addresses. The sign-in page then opened with the new redirect address.
  - **The tenant was renamed** to Invoklar, because its name is what the sign-in page shows. Graph confirmed the
    new name.

**Emails out (`mail.invoklar.de`):**
- The four records were added; `mail-domain.ps1 -Verify` showed Domain, SPF, DKIM and DKIM2 all Verified.
- **Checked on prod:**
  - **From:** the confirmation came from "Invoklar" `<noreply@mail.invoklar.de>`.
  - **Inbox or spam:** it landed in the Gmail inbox, not spam.
  - **Authentication:** SPF and DKIM passed, signed for `mail.invoklar.de`.
  - **The change from before:** M6b's Azure-managed domain always landed in spam.
  - **DMARC shows "none":** the domain has no DMARC record yet.

**Invoices by email (`in.invoklar.de`):**
- **Mailgun:** a Free account without a card, and the domain in the EU region. Mailgun's check showed both MX
  records, SPF and DKIM verified.
- **The rest:** the owner set the webhook signing key at a hidden prompt. The prod variables were set, and the
  release (b7c96bd) was approved; its smoke test passed against `https://app.invoklar.de`.
- **The route:** `match_recipient(".*@in.invoklar.de")` → `forward(<n8n>/webhook/inbound-email)` and `stop()`, with no
  `store()`.
- **The first real email:** a sample XRechnung was forwarded from Gmail to the owner's address.
  - **Mailgun:** accepted it and posted it to n8n in 1.4 s; the email was 15,303 bytes. n8n answered 200.
  - **The API:** answered 200 `recorded` in 38 ms.
  - **Settings:** showed "no new invoice". **The file never arrived.**
- **Why:**
  - Gmail gives every attachment a `Content-ID`; the raw message showed `Content-Disposition: attachment`, a
    `Content-ID`, and no `cid:` in the HTML.
  - Mailgun lists every Content-ID in `content-id-map`. The workflow took the map alone as "shown inside the
    email" and dropped the invoice as if it were a logo.
  - **Why the tests missed it:** the simulated posts sent the map without an HTML body.
- **The fix (PR #68, test first):**
  1. The regression test: a Gmail-style attachment must arrive. CI failed on exactly that test with
     `assert [] == ['xrechnung.xml']`; the other 9 passed.
  2. The logo test now sends the HTML that shows the logo, as Mailgun does.
  3. The workflow now counts an attachment as inline only if the HTML refers to it (`cid:<id>`). The API's
     small-image rule stays as the second net.
  4. CI then passed: all 10 workflow tests. Merged as d0e1623.
- **Checked again on prod after its release** (the owner approved; smoke passed; n8n on a new revision):
  - **A new email with the same file:** "1 new invoice". It was read within about a minute: Mustermann GmbH,
    18383, €233.00, Checked.
  - **The same file once more:** "no new invoice, 1 already there". There is no second document.
- **A second, smaller bug seen there:** the activity list showed `document.uploaded` and
  `document.received_by_email` as raw keys. Both had no label since they were added (M1 and M6a).
  - **The fix:** a test that renders every action the API records for an organisation, in both languages (it
    failed on exactly those two), then the labels.
  - **It ships with M10c** (553b45c).
- **Privacy, checked:** Mailgun's log offers no copy of a forwarded email ("Quick view", "MIME" and "Resend" are
  greyed out). That matches Mailgun's docs (forward stores nothing) and our privacy policy.

**Gotchas:**
- **Mailgun's signup ticks "Add a credit card to remove the limit!" by default.** Ticked, it starts a 30-day
  trial of a paid plan. Unticked, the free plan allows 100 emails a day.
- **Routes in Mailgun's new UI** are under Receiving → the Routes tab → the arrow next to "Create forwarding rule".
- **Azure gives the email domain's DKIM names relative to that domain.** In the `invoklar.de` zone they need
  `.mail` appended, so `mail-domain.ps1` now prints full names.
- **INWX's MX row has a separate priority box** between the type and the value.
- **INWX sessions expire** after a short idle time, and the owner signs in again.
- **`az monitor log-analytics query` wants to install an extension.** `az rest` against
  `api.loganalytics.io/v1/workspaces/<id>/query` needs none.

## 2026-12-14 (night) — M10c: the launch material, and M10 done

**The owner's answers:** the Azure "payment past due" and Mailgun "account canceled" emails were checked and are
fine. Yes to a DMARC record, and start M10c.

**GIFs, recorded on prod with test data only** (Chrome GIF recorder, window about 1280 × 800):
1. **A wrong total explained:** the official sample XRechnung with `PayableAmount` and `TaxInclusiveAmount` changed
   from 233.00 to 253.00 (number 18384). It went Received → Being checked → "Please check, 1 error" in about a
   minute (the validator started from zero). KoSIT 1.6.3 rejected it with BR-CO-15, explained in plain English.
2. **AI reading:** a synthetic PDF from the evaluation set (synthetic-003, fictional companies) was read within
   about 10 seconds (the worker was already running). Every field matched the PDF (supplier, VAT ID, number,
   dates, IBAN, 5,360.49 + 1,018.49 = 6,378.98), with one hint (no delivery date). Then approved.
3. **German:** the same two documents in German, and `/hilfe` with the measured numbers. The language cookie was
   set for this tab only and removed afterwards.
- **Not recorded:** Settings (it shows the secret inbox address) and the activity list (its label fix ships with
  this PR). The export GIF would download a ZIP, so it waits for the owner's yes.

**The material:**
- **README** rewritten around the live link: what it does, the GIFs, results with evidence (new rows for email in
  and out, the cold start and the cost), a small architecture diagram, the milestone table. The old prod host is
  gone from the README and the pilot guide.
- **The write-up** is final: the live link, the cost with the domain (about €10.2), and the Gmail bug as plan change 8.
- **The demo script** (`docs/launch/demo-script.md`), English and German, with a shot list and what to hide.
- **`launch-private/`** (git-ignored): LinkedIn drafts in English and German with the pilot invitation, and seven
  CV bullets, each with its evidence.
- **M10.md:** Like I'm 10, Technical, For interviews, and the claims audit: 28 claims, 3 with a caveat (one Gmail
  inbox for deliverability, one cold-start measurement, Azure costs since 2026-12-12 not read yet).
  - **Removed in the audit:** the "second request" cold-start times (not written down anywhere) and "€4–6 a month
    for a warm copy" (that estimate was for n8n).
- **ARCHITECTURE:** the title, the status, the diagram and a "Added in M10b" section with the three subdomains.
- **The runbook** has a DMARC step (§10).
- **Branches:** the three merged Dependabot branches (#65–#67) deleted; #8's branch stays (closed, not merged).

**Gotchas:**
- **INWX signs out after a while,** so adding a record needs the owner's login first.
- **Chrome's "ask where to save" setting** holds each GIF download until someone picks a folder; the extension
  can't answer that dialog.
- **`/en` is a 404:** the app keeps the language in a cookie, not in the path.

## 2026-12-15 — DMARC added; the GIFs recorded again

**DMARC:** the owner signed in to INWX, and I added `_dmarc` TXT `v=DMARC1; p=none` (TTL 3600) to the
`invoklar.de` zone. INWX's nameserver, 1.1.1.1 and 8.8.8.8 returned it within a minute. Report-only, no `rua`
([runbook §10](runbooks/launch-domain.md)).

**The GIFs, second take:** the first take's three downloads waited in Chrome's "Save as" dialogs, which were closed.
This time each frame was saved as a screenshot and the GIFs were built locally with Pillow (an orange ring marks
each click), so no download was needed. New test files, so nothing counted as a duplicate:
1. **Wrong total:** the official sample with number 18385 and 263.00 instead of 233.00. Received → Being checked
   → "Please check, 1 error" took between 58 and 83 seconds (still "Being checked" at 58 s, done at the next look),
   because the validator started from zero (prod had gone idle).
   KoSIT 1.6.3 rejected it with BR-CO-15.
2. **AI reading:** synthetic-001, a German letter invoice (fictional companies). Read within about 10 seconds:
   Jopich GmbH & Co. KG, RE-2026-4881, 09.01.2026, due 23.01.2026, 324.03 + 61.57 = 385.60, VAT ID and IBAN as
   printed. Approved.
3. **German:** both documents in German and `/hilfe`. The language cookie was set for the tab and removed after.
- **Sizes:** 370, 430 and 380 KB (1176 × 575, 128 colours).
- **The first take's documents** (18384 and synthetic-003) stay in the owner's test inbox.

## 2026-12-26 — After the launch posts: the first pilot week

**The posts:** the English launch post went out on LinkedIn on 2026-12-15 and the German one on 2026-12-17 (scheduled,
written for customers: freelancers, small businesses, trades, clubs). After 11 days: 436 and 202 impressions,
15 reactions, 2 comments. Both comments got a reply (the owner approved the text). One came from a small company
building a browser-based XRechnung check, proposing a swap of broken test files: we said yes if the files are
synthetic and may be reused in our tests, and that every explanation text is already public (MIT).

**The pilot report** ([2026-12-26](pilot/reports/2026-12-26.md)): 0 accounts, 0 documents, with the owner's account
left out. The temporary firewall rule was removed (checked).

**Learned:**
- **Reach isn't recruitment.** About 630 impressions brought no sign-up, and we can't see how many people opened the
  app: the web app has no page-view telemetry, so the step between "saw the post" and "signed up" is invisible.
- **The comment that came was a peer, not a customer.** Posts in the owner's network reach engineers and students
  more than businesses that receive invoices.

**Docs:** M10.md's M10c status now names PR #69 (on prod since 2026-12-15).
