# M9a — Security: row-level security, every route tested, ZAP and ASVS Level 1

> **Status: ✅ done (2026-12-11)** in [PR #53](https://github.com/LomadaDharmateja/belegfluss/pull/53). M9b (GDPR
> retention, the audit-log viewer, the EU AI Act assessment, the load test, the restore drill) follows.
> - **Decisions:**
>   - [ADR-0038](../decisions/0038-row-level-security-fail-closed.md): row-level security, failing closed
>   - [ADR-0039](../decisions/0039-network-exposure-accepted-until-paying-users.md): two networking risks accepted
> - **The review:** [OWASP ASVS 5.0 Level 1 checklist](../security/asvs-l1.md), with ZAP's scans.

## Like I'm 10

Belegfluss keeps every business's invoices in one big cupboard.
- **Before:** the person at the desk (the API) checked who you are and only handed out your own folders.
- **Now there's a second lock, on the cupboard itself (the database):** it only opens the drawers the desk
  says you may see. If the desk forgets to say, every drawer stays shut.
- **We tried every door:** a robot knocked on all 14 doors that lead to a business's folders, as a stranger. All
  14 said "no such thing here".
- **We checked the building against a long official list (OWASP ASVS):**
  - 43 items were already fine
  - 5 we fixed
  - 3 we wrote down as known and accepted, with the reason
  - 19 don't apply (for example password rules: Belegfluss has no passwords)
- **A friendly inspector robot (ZAP) now walks around the outside every week** and writes down what it sees.

## Technical

### The decisions

| Question | Chosen | Why |
|---|---|---|
| Second lock below the code | **PostgreSQL row-level security**, forced on the owner, failing closed (ADR-0038) | A forgotten `org_id` filter returns nothing instead of another organisation's data |
| How a process says whom it serves | `set_config('app.scope'/'app.org_ids', …, true)` per transaction, from SQLAlchemy's `after_begin` | No new roles or identities; can't leak across pooled connections |
| How to prove it | **The whole API suite (372 tests) runs as a non-superuser owner,** like Azure's app identity | Every code path must set its scope, or a test fails |
| Every route checked | A test reads all routes from the OpenAPI schema | A new route without `require_membership` fails CI |
| DAST | **OWASP ZAP baseline,** passive, weekly, pinned by digest | No attacks against a live system; findings triaged in the checklist |
| The review | **ASVS 5.0 Level 1,** all 70 requirements from OWASP's CSV | A checklist an employer recognises, with evidence per row |
| Networking | **Accepted** (ADR-0039): public database endpoint (Entra-only), validator reachable in the environment | €0; private endpoints would cost about €7 a month each |

### How it works

1. **Row-level security** (`migrations/versions/20261211_3f6b8d2a1c90_row_level_security.py`, `db.py`):
   - **The rule:** `app_may_see(org_id)` lets a row through for the `system` scope or a listed organisation.
     - It is forced on ten tables, with `USING` and `WITH CHECK`.
     - **`audit_events`** takes rows without an organisation from a user's request, but only the system reads them.
   - **The API:** `current_user` scopes the request to the user's member organisations; a new personal
     organisation is added at once.
     - **The token and key routes** (`/public/*`, `/automation/*`) use `get_system_session`.
   - **The worker, the sweep, the email jobs, the migrations and the pilot report** run as `system`.
   - **A detail found by the tests:** `INSERT … RETURNING` checks the *read* policy. Audit timestamps are now set in
     Python, so no `RETURNING` is needed.
2. **Tests:**
   - **The setup:** `conftest.migrated_db` creates `belegfluss_app` (no superuser, no BYPASSRLS), which runs the
     migrations and owns the tables. `system_sessions()` is for tests that inspect rows.
   - **`test_rls.py`:**
     - no scope sees nothing and writes nothing
     - an organisation sees only its own rows
     - the scope doesn't survive into the next session
     - every table with an `org_id` has forced RLS
   - **The pilot report test** uses an unscoped session, like psql. The report sets `app.scope` itself.
3. **Every organisation route:**
   - **The test:** `test_every_organisation_route_answers_404_to_a_non_member` (14 routes).
   - **Proven to catch a mistake:** with `require_membership` removed from `GET /orgs/{org_id}/inbound`, it failed on
     exactly that route.
4. **Fixes from the review** (each with a test or a smoke check):
   - **XML (V1.5.1):** `reading/xr.py` parsed with lxml's default, which expands internal entities. It now uses the
     shared `RESTRICTIVE_PARSER`.
   - **API headers (V3.4.1, V3.2.1):** HSTS, `nosniff` and `Cache-Control: no-store` on every response; JSON gets
     `default-src 'none'; frame-ancestors 'none'`; no `server: uvicorn`.
   - **Docs:** `/docs` and `/openapi.json` are off unless `BELEGFLUSS_API_DOCS` (Compose switches them on).
   - **Web:** HSTS, and a first content policy (`frame-ancestors 'none'; base-uri 'self'; object-src 'none';
     form-action 'self'`).
   - **Dependencies (V15):**
     - a remediation policy in `SECURITY.md`
     - Dependabot's backlog applied in one release: setup-node, setup-uv, uv_build, and the validator on Java 25 LTS
     - Dependabot no longer bundles majors; TypeScript 7 and non-LTS Node are held with reasons
5. **DAST** (`.github/workflows/dast.yml`):
   - ZAP baseline against dev's web app and `/health`, weekly and by hand.
   - The reports are artifacts. A FAIL or a broken scan fails the run.

### Results (evidence)

| What | Result | Evidence |
|---|---|---|
| RLS tests | 9 passed (red first: the scope functions didn't exist) | `test_rls.py`; commit "test(rls)" before "feat(rls)" |
| The whole API suite under RLS | **372 passed**, 9 skipped (the n8n workflow tests, which run in their own CI job and pass) | local run 2026-12-11; CI on PR #53 |
| Every organisation route | 14 of 14 answer 404 to a non-member; the test fails when one check is removed | `test_tenant_isolation.py` |
| ASVS 5.0 Level 1 | 43 pass, 5 fixed, 3 accepted, 19 not applicable, of 70 | [asvs-l1.md](../security/asvs-l1.md) |
| ZAP before the fixes | no FAIL; Medium: web without CSP, `/docs` without CSP, anti-framing or SRI | run 48828853017 |
| TLS | 1.0 and 1.1 refused, 1.2 and 1.3 accepted; plain HTTP → 301 | `openssl s_client` and `curl` against dev |
| The validator on Java 25 | `openjdk 25.0.5.1 LTS`; the 8 validation tests pass | `test_validation.py` |

### Found while doing it

- **Alembic and SQLAlchemy 2:** a statement before `begin_transaction()` opened a transaction Alembic joined and
  never committed. The first migration run created nothing. `env.py` now commits right after setting the scope.
- **Superusers bypass RLS, and owners do too unless it's forced.** Tests run as a superuser would have passed with
  no RLS at all. Running them as the owner is what makes them mean something.
- **One Dependabot group bundled TypeScript 7 with 15 safe updates,** and the whole group failed.

### Not done, and why

- **Script and connection rules in the web's content policy:** they need nonces and a browser check of the Entra
  sign-in. ASVS V3.4.3 is Level 2. Accepted in the checklist.
- **Cross-origin isolation headers (COOP, COEP, CORP):** Low in ZAP; Level 2.
- **Rate limits on `/public/*`:** the link tokens have 128 random bits, so guessing isn't feasible. Anti-automation
  is Level 2 (V2.4.1).
- **Private networking:** accepted (ADR-0039).

## For interviews

**What I can say (about a minute):**
- I added PostgreSQL row-level security as a second lock under the API's membership checks.
  - Each transaction tells the database which organisations it serves, with transaction-local settings, so a pooled
    connection can't leak them.
  - If a code path forgets, it sees nothing: it fails closed.
- The important detail: superusers and table owners bypass RLS. So the tests create a normal role that owns the
  tables, exactly like the app identity in Azure, and the whole suite of 372 tests runs under RLS. That found every
  path that needed a scope.
- A second test reads every route from the OpenAPI schema and calls it as a stranger. I proved it works by removing
  one membership check and watching it fail on that route.
- I reviewed the system against OWASP ASVS 5.0 Level 1, all 70 requirements, with evidence per row. I fixed five
  things, including an XML parser that still expanded internal entities, and wrote down three accepted risks.
- ZAP runs weekly against dev; its first scan drove the header fixes.

**Likely questions:**
- **Why not a separate database role for the worker?** It would need a second managed identity per environment.
  The scope variable gives the same separation with one role, and fails closed.
- **What does "fail closed" mean here?** With no scope set, `app_may_see` is false for every row, so reads return
  nothing and writes are refused.
- **What did ZAP find?** No high risks. The Medium findings were a missing web CSP and the Swagger docs page. I
  turned the docs off outside local development, added HSTS and `nosniff`, and a first CSP.

## Claims audit (end of M9a)

| # | Claim | Status | Evidence |
|---|---|---|---|
| 1 | Superusers and BYPASSRLS roles bypass RLS; owners unless forced; RI checks bypass it; `set_config(…, true)` is transaction-local | ✅ confirmed | [PostgreSQL 18 docs](https://www.postgresql.org/docs/18/ddl-rowsecurity.html), [functions-admin](https://www.postgresql.org/docs/18/functions-admin.html) |
| 2 | Ten tables have forced RLS; `memberships` is the only `org_id` table without it | ✅ confirmed | `test_every_table_with_an_organisation_has_forced_row_level_security` |
| 3 | 372 API tests pass as a non-superuser owner | ✅ confirmed | local run 2026-12-11; CI on PR #53 |
| 4 | 14 organisation routes, each 404 for a non-member; the test catches a removed check | ✅ confirmed | the route test; the check with `GET /orgs/{org_id}/inbound` |
| 5 | ASVS 5.0 Level 1 has 70 requirements: 43 / 5 / 3 / 19 | ✅ confirmed | OWASP's CSV; [asvs-l1.md](../security/asvs-l1.md) |
| 6 | `xr.py` expanded internal entities before the fix | ✅ confirmed | the test was red ("INJECTED"), then green |
| 7 | Sign-in uses email one-time codes; no passwords exist | ✅ confirmed | `entra-signin.ps1` (`EmailOtpSignup-OAUTH`) |
| 8 | TLS 1.0/1.1 refused, 1.2/1.3 accepted; HTTP → 301 | ✅ confirmed (dev, 2026-12-11) | `openssl s_client`, `curl` |
| 9 | ZAP's first scan: no FAIL; the Medium findings as listed | ✅ confirmed | run 48828853017 (reports as artifacts) |
| 10 | Private endpoints cost about €7 a month each | ✅ confirmed | Retail Prices API, "Standard Private Endpoint": €0.0091 an hour × 730 = €6.64 a month, plus data processed (read 2026-12-11) |
