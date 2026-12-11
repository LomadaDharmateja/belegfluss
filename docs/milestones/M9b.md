# M9b — GDPR features, EU AI Act, load test, restore drill

> **Status: ✅ done (2026-12-11)** in [PR #58](https://github.com/LomadaDharmateja/belegfluss/pull/58) and the PR
> that adds this file. With [M9a](M9a.md), M9 is complete.
> - **Evidence:** [docs/milestones/m9/](m9/).
> - **The EU AI Act assessment:** [docs/legal/eu-ai-act.md](../legal/eu-ai-act.md).
> - **The drill script:** `scripts/azure/restore-drill.ps1`. **The load test:** `scripts/load/dev.js`, `load.yml`.

## Like I'm 10

- **A timer for old papers:** each business can now say "throw my papers away after a year" (or 3, 6, 24 months).
  Nobody's papers are thrown away unless they choose it.
- **A diary:** each business can see what happened in its account, like "document deleted" or "settings changed",
  but never what's inside a document.
- **The new EU rules for AI:** we read them and wrote down what they mean for us. Our AI only copies numbers off
  invoices, and a person checks everything. That's a "low risk" use, and we already explain it clearly.
- **Can we get our data back if something breaks?**
  - We practised it. Bringing back the whole database to a chosen moment took 8 minutes, and every count matched.
  - A deleted file came back in 3 seconds.
- **Lots of visitors at once:**
  - The API stayed fast every time.
  - The web pages were fast once two helpers were running.
  - When everybody arrives at once and only one helper is awake, the pages are slow for about a minute and a half,
    until the second helper is ready. We wrote that down and didn't move the goalposts.

## Technical

### The decisions

| Question | Chosen | Why |
|---|---|---|
| Retention default | **Off**; 3, 6, 12 or 24 months per organisation (owner's decision) | Users must keep invoices 8 years themselves; no surprise deletions |
| How expired documents go | **Like a manual delete,** in the sweep: the file first, then the rows; audited `document.expired`; 100 a run | One proven path; a failed file deletion keeps the document for the next run |
| Who sees the activity | **Members of the organisation,** under Settings | The audit log already has the right data (IDs and actions only); RLS keeps it per organisation |
| AI Act sources | **The official text** from the EU Publications Office | EUR-Lex refuses automated reads |
| Load test target | **Dev's public surface,** with thresholds stated before the run | Signed-in paths need a person: sign-in uses email one-time codes |
| Restore drill | **A point-in-time restore as a temporary second server,** compared by row counts, then deleted | Tests the real backup without touching the live server; the free tier covers the hour |

### How it works

1. **Retention** (`retention.py`, migration `8d1e4b6a2f37`, `routes/organization.py`):
   - **The column:** `organizations.retention_months`, with a check constraint (3, 6, 12, 24 or NULL).
   - **The setting:** `GET`/`PUT /orgs/{org_id}/retention`, audited `retention.changed`.
   - **The sweep** runs `expire_documents` every 15 minutes.
2. **Activity:** `GET /orgs/{org_id}/activity?before=…&limit=…` returns the organisation's audit events, newest
   first: the action, when, and `you`, `member` or `system`.
3. **Web** (`Retention.tsx`, `Activity.tsx`, `OrganisationRecordSections.tsx`):
   - **Settings** shows both, in German and English.
   - **Retention** warns before saving a period.
   - **Activity** names known actions and shows unknown ones as stored.
   - **The privacy policy** names both (dated 2026-12-11).
4. **The EU AI Act** (`docs/legal/eu-ai-act.md`):
   - **Role:** Belegfluss is the provider of an AI system (the AI reading of plain PDFs and photos).
   - **Risk:** not high-risk (Annex III doesn't cover it).
   - **Art. 50:** no duty (no chat; reading doesn't "substantially alter the input data").
   - **Art. 4, AI literacy,** applies.
5. **The restore drill** (`restore-drill.ps1`):
   - row counts as admin with `SET app.scope = 'system'`
   - `az postgres flexible-server restore` to a chosen moment
   - the same counts on the copy, then the copy deleted
   - a file in its own container: deleted, undeleted, compared
6. **The load test** (`scripts/load/dev.js`):
   - 30 iterations a second for 5 minutes after a warm-up: a web page, `/health`, and a 401 from `/me`
   - **Thresholds:** web p95 < 1 s, API p95 < 400 ms, failed < 0.1 %. A miss fails the run.

### Results (evidence)

| What | Result | Evidence |
|---|---|---|
| Retention and activity, API | 12 tests (red first): off by default, only 3/6/12/24, audited; the sweep deletes only older documents, with the file; a failed file deletion keeps the document; activity newest first, paged, never another organisation's | `test_retention.py`, `test_activity.py` |
| Every organisation route | 17 routes, each 404 for a stranger | `test_tenant_isolation.py` |
| Web | 92 tests pass, including 5 new ones (German and English) | `vitest` |
| Restore drill, database | **8.1 min** to restore; all six tables' counts equal (1, 1, 12, 11, 19, 52) | [azure-checks.md](m9/azure-checks.md) |
| Restore drill, files | a deleted file restored from soft delete in **2.9 s**, content equal | [azure-checks.md](m9/azure-checks.md) |
| RLS in Azure | dev's database: forced, the admin doesn't bypass it; no scope = 0 documents, system = 12 | [azure-checks.md](m9/azure-checks.md) |
| Load, run 1 (overlapped the M9a deploy) | API p95 142 ms ✅; **web p95 2.4 s ❌**; 0 failed of 27,393 | [load-run1-during-deploy.json](m9/load-run1-during-deploy.json) |
| Load, run 2 (the web scaled from 1 to 2 copies during it) | API p95 148 ms ✅; **web p95 2.8 s ❌**, max 28 s; 0 failed of 27,432 | [load-run2.json](m9/load-run2.json), the Container Apps system log |
| Load, run 3 (2 warm web copies from the start) | API p95 78 ms ✅; **web p95 359 ms ✅**; 0 failed of 27,906 | [load-run3-warm.json](m9/load-run3-warm.json) |
| Load, run 4 (from 0 copies, readiness check = HTTP `/`) | API p95 81 ms ✅; **web p95 18.2 s ❌**: 141 failed readiness checks (rendering `/` is too slow under load), so copies left the rotation; 0 failed requests | [load-run4-cold-http-probe.json](m9/load-run4-cold-http-probe.json), the system log |
| Load, run 5 (from 0 copies, readiness check = TCP) | API p95 78 ms ✅; **web median 152 ms, p95 3.5 s ❌**; no failed checks; the second copy served about 80 s after the load step; 0 failed of 27,195 | [load-run5-cold-tcp-probe.json](m9/load-run5-cold-tcp-probe.json), the system log |

### Found while doing it

- **The web target is met with two warm copies, not when starting from zero.** Five runs, all with 0 failed
  requests:
  - **Run 3:** two copies already warm, web p95 359 ms.
  - **Run 5:** from zero, the median is 152 ms. But for about 80 seconds one copy at 0.25 vCPU carries 30 page views
    a second until the second copy is ready, and those requests push the p95 to 3.5 s.
  - **Accepted for the pilot** (a few users, not 30 page views a second).
  - **Two ways to meet it from cold, for later:**
    - scale out earlier (a lower HTTP concurrency per copy)
    - more CPU per copy (0.5 vCPU; it costs only while copies run)
- **My readiness-check fix made it worse first.**
  - The web app had no readiness check, so I added an HTTP check of `/` (PR #58).
  - Rendering a page under load is slower than the check's timeout: 141 failures in five minutes, copies taken out of
    rotation, p95 18.2 s (run 4).
  - A TCP check, which only asks whether Next.js listens, fixed that (PR #59, run 5: no failures).
- **The restore drill's first run:**
  - a fixed 90-second wait was too short for a new role assignment
  - PowerShell 5.1 stopped on `az`'s progress output
  - Both are fixed; the temporary server was deleted anyway.
- **next-intl keys can't contain dots,** so the action names are nested by their parts (`document.expired` →
  `actions.document.expired`).

### Not done, and why

- **Uploads and signed-in reads under load:** sign-in uses email one-time codes, which a script can't receive.
  - **Measured instead:** the public surface, and the worker's scaling in M8 (KEDA).
  - **Accepted for now.** A test account with a token from a script needs a different sign-in method in the dev
    tenant.
- **The AI-literacy help text** ("how AI reading works and where it fails"): before M10, as the assessment says.

## For interviews

**What I can say (about a minute):**
- For GDPR I added storage limitation as a real feature:
  - each organisation can have documents deleted 3 to 24 months after upload, off by default
  - expired documents go through the same audited path as a manual delete
- I exposed the audit log to the organisation's members as an activity view: IDs and actions only, and row-level
  security keeps it per organisation.
- I wrote an EU AI Act assessment from the official text. We're the provider of an AI system that only copies values
  off invoices, with a person approving everything: not high-risk, no Article 50 duty, but AI literacy applies.
- I practised a restore: a point-in-time restore of PostgreSQL in about 8 minutes with matching row counts, and a
  file back from soft delete in 3 seconds, all scripted.
- The load test found a real limit: from zero, the web app is slow for about 80 seconds until a second copy runs. My
  first fix, a readiness check of `/`, made it worse under load; a TCP check fixed that. I documented the missed
  target and its cause instead of moving the target.

**Likely questions:**
- **Why is retention off by default?** German tax law makes businesses keep invoices for 8 years. Deleting by
  default could destroy records they still need, so it's their choice, with a warning.
- **How do you know the backup works?** I restored it and compared row counts table by table, with timings,
  scripted so anyone can repeat it.
- **What did the load test show?**
  - The API holds about 60 requests a second at a p95 under 150 ms, every run.
  - The web app meets its target with two warm copies. From zero, one 0.25-vCPU copy is overloaded for about 80
    seconds until the second is ready, so the 5-minute p95 misses.
  - I also learned not to point a readiness check at a page that renders: under load it failed and made things
    worse. A TCP check fixed that.

## Claims audit (end of M9b)

| # | Claim | Status | Evidence |
|---|---|---|---|
| 1 | Retention is off by default; only 3, 6, 12, 24 months; audited | ✅ confirmed | `test_retention.py`; the check constraint in migration `8d1e4b6a2f37` |
| 2 | Expired documents go file first, then rows; a failed file deletion keeps the document | ✅ confirmed | `test_the_sweep_deletes_only_documents_older_than_the_period`, `test_a_file_that_cant_be_deleted_keeps_its_document_for_the_next_run` |
| 3 | The activity view shows only the organisation's events, with action, time, actor and target | ✅ confirmed | `test_activity.py` (the field set is asserted) |
| 4 | The AI Act roles, risk class, Art. 50 and Art. 4 as assessed | ⚠️ caveat | From the official text; an engineering assessment, not legal advice; later amendments not checked ([eu-ai-act.md](../legal/eu-ai-act.md)) |
| 5 | Database restored in 8.1 min with equal counts | ✅ confirmed | the drill output, [azure-checks.md](m9/azure-checks.md) |
| 6 | A file restored from soft delete in 2.9 s | ✅ confirmed | the drill output |
| 7 | RLS is active in Azure: no scope sees 0 documents | ✅ confirmed | [azure-checks.md](m9/azure-checks.md) |
| 8 | The API meets p95 < 400 ms in every run | ✅ confirmed | the five load summaries (p95 78–148 ms) |
| 9 | The web meets p95 < 1 s with two warm copies, not from zero | ✅ confirmed | runs 3 and 5, the system logs |
| 10 | The HTTP readiness check failed 141 times under load; TCP had no failures | ✅ confirmed | the system log for runs 4 and 5 |
| 11 | No failed requests in any load run | ✅ confirmed | `http_req_failed` rate 0 in all five summaries |

