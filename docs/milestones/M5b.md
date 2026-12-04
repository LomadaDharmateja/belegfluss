# M5b — Ready for real users: data rights, terms with AVV, legal pages

> **Status: ✅ done (2026-12-04).** Built and merged in PR [#25](https://github.com/LomadaDharmateja/belegfluss/pull/25)
> (2026-12-03), smoke fix in PR [#26](https://github.com/LomadaDharmateja/belegfluss/pull/26); verified on dev with a
> second account and live on prod. Decision: [ADR-0027](../decisions/0027-data-rights-and-legal-pages-for-the-pilot.md).
> Legal notes: [docs/legal/](../legal/README.md). Runbook: [data requests](../runbooks/data-requests.md).

## Like I'm 10

Before strangers can use Belegfluss, three things have to be true:
- **They can see who runs it** and what happens to their invoices: an Impressum and a privacy page, in German and
  English.
- **They agree to the rules first:** one box to tick. A second box, "you may use my invoices to get better at
  reading", is optional and starts empty.
- **Their data is theirs:**
  - one button downloads everything
  - another deletes everything, after they type a word so it can't happen by accident

## Technical

### The four decisions (owner, 2026-12-03)

| Decision | Chosen | Not chosen |
|---|---|---|
| Impressum address | the owner's own, read **at runtime** from GitHub secrets: public on the site, never in git | a paid address service (€5–15 a month) |
| Sign-in accounts (email, display name) | the app records the request; the **owner's script** deletes them in the External ID tenant | the API deleting them with a cross-tenant federated credential: a powerful permission, unverified for External ID |
| Browser telemetry | **none**: only strictly necessary storage, so no cookie banner (§ 25 (2) no. 2 TDDDG) | the JS SDK with a consent banner, or cookieless |
| Research use | an **optional, unticked** consent, revocable, recorded with version and time | none |

### How it works

| Piece | Where | What it does |
|---|---|---|
| Terms gate | `tenancy.user_who_accepted_terms`, `legal.TERMS_VERSION` | organisation routes answer `403 terms.required` until the current version is accepted; `/me` routes never need it |
| Accept and consent | `POST /me/terms`, `PUT /me/research-consent` | record version and time; every change goes to the audit log; an old version gives 409 |
| Export | `GET /me/export`, `account.collect_export`, `account.build_zip` | a ZIP with every original, `data.json` and `LIESMICH.txt`/`README.txt`; 500 documents or 200 MB at most |
| Deletion | `DELETE /me {"confirm": "DELETE"}`, `account.delete_account` | **one transaction:** sole organisations (cascade), the user, a `signin_deletions` row, `user.deleted` with IDs only; **then** the blobs `orgs/<org_id>/` |
| Safety net | `Worker.remove_orphan_blobs` (worker loop and sweep job) | deletes blob folders whose organisation is gone, at most 10 per run |
| Sign-in accounts | `scripts/azure/signin-deletions.ps1` | reads the requests as the database's Entra admin, deletes in Graph including the recycle bin, removes the row |
| Legal pages | `apps/web/src/app/{impressum,datenschutz,nutzungsbedingungen}`, `src/legal/` | German binding, English translation; the AVV and TOMs are the terms' annex; the footer is on every page |
| Impressum values | `infra/environment` (`sensitive`), `deploy-environment.yml`, `scripts/azure/impressum.ps1` | GitHub environment secrets → Terraform → the `web` app's settings |
| Release check | `scripts/deploy/smoke.sh` | the legal pages answer, the Impressum is filled, CORS allows DELETE |

**Why the database goes first and the files second:**
- The data is unreachable as soon as the transaction commits.
- A failed file deletion leaves only orphan files, which the sweep removes.
- Going the other way, a failure halfway would leave a working account with missing files.

### Results (evidence)

| Check | Result | Evidence |
|---|---|---|
| Tests | API 287 passed, 1 skipped; web 60 unit and 8 Playwright tests; build, lint, mypy, ruff clean | PR #25 CI, local runs 2026-12-03 |
| Export completeness and isolation | every document of every status, invoice model, findings, reviews, audit; nothing of another user | `tests/test_account.py` |
| Deletion | rows (cascade) and blobs gone, another user untouched, `signin_deletions` row, IDs-only audit | same |
| Privacy | the file-name marker appears in no export or delete span or log | `tests/test_telemetry.py` |
| Sweep cap | 12 orphan folders: 10, then 2, then 0 | `tests/test_account.py` |
| Dev release | the first release failed its smoke test, a false alarm (below); fixed in PR [#26](https://github.com/LomadaDharmateja/belegfluss/pull/26), and the re-release passed | release runs for PR #25 and #26 |
| Dev walkthrough (second account) | every step passed (below) | 2026-12-04, read-backs below |
| Prod | approved by Claude at the owner's request after the dev walkthrough; plan and apply, migration and smoke test passed; legal pages 200 in German and English; the Impressum shows name, address and email; CORS allows DELETE; the owner's account hasn't accepted the terms yet (0 of 1 users) | release run for PR #26, 2026-12-04 |

### The dev walkthrough (2026-12-04)

A second, throwaway account (another email address of the owner), with an official test invoice and a
synthetic PDF only.

1. **Sign-up and terms:** the acceptance card came first.
   - The account accepted the terms and ticked the research box.
   - `POST /me/terms` and `PUT /me/research-consent` returned 204.
   - `/me` read back terms `2026-12-04` and consent `true`.
2. **Uploads:**
   - the XRechnung test suite's `01.05a` UBL invoice → "Checked"
   - a synthetic PDF, read by AI → "Please check"
3. **Settings → Download:** a 46.7 KB ZIP.
   - `LIESMICH.txt`, `README.txt`, `data.json` and both originals.
   - The originals are byte-identical to the uploads (SHA-256).
   - `data.json` holds:
     - the user, with sign-in IDs, terms and consent
     - both documents with their invoice data and 1 finding
     - 5 organisation audit events and 3 user events
4. **Research consent withdrawn:** `/me` read back `false`, and the audit log has `consent.research.withdrawn`.
5. **Delete (typed "DELETE"):** `DELETE /me` returned 204, and the app signed out. Read back as the database's
   Entra admin:
   - **Rows:** 0 for the user, organisation, memberships, documents and organisation audit events.
   - **PostgreSQL's delete counters:** 2 documents, 2 invoices, 1 finding, 1 organisation, 1 user, 5 audit events.
   - **Audit:** `org.deleted` and `user.deleted`, with IDs only and no organisation. The user's earlier events stay,
     with the actor set to NULL.
   - **Blobs:** both originals got `202 Accepted` on DELETE in the same second, per the API's dependency telemetry.
     They weren't listed directly: the owner has no blob data role, by design.
   - **Sign-in request:** one `signin_deletions` row, with the account's object ID.
6. **The owner script (`signin-deletions.ps1 -Environment dev`):**
   - It listed 1 request and deleted that sign-in account.
   - Graph then answered 404 for both the user and the recycle bin.
   - The row was gone, and no firewall rule was left.
7. **Privacy:**
   - **File names and content:** 0 hits for the two file names, the supplier name or either invoice number in
     1,929 telemetry rows (all tables, last 2 hours).
   - **Client IPs:** masked (`0.0.0.0`) in every request row over 7 days, 896 of 896 on dev and 127 of 127 on
     prod.

**Not walked through on dev:** signing up again with the same address. The sign-in object is deleted, so a new
sign-up gets a new object ID and a new, empty account. A test covers it:
`test_signing_in_again_after_deletion_starts_with_an_empty_account`.

### Found while verifying

- **A smoke test that always failed:** the release check looked for the "not configured" message to detect an
  empty Impressum. Next.js embeds every UI message in every page's HTML, so the text was always there. Now the
  check looks for the rendered `<address>` block. That gives 1 match on dev and 0 locally without the details.
- **The database admin can read and write every table:**
  - **Planned:** the migration grants `SELECT, DELETE` on `signin_deletions` to `azure_pg_admin`, assuming the
    owner's admin couldn't read app-owned tables.
  - **Found:** on Azure Database for PostgreSQL flexible server, `azure_pg_admin` holds `pg_read_all_data`.
    Microsoft documents this for versions 16 and 17
    ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/postgresql/extensions/concepts-extensions-considerations)).
    On our server (18) it also holds `pg_write_all_data`, observed with a role query on 2026-12-04.
  - **So:** the grant is redundant but harmless, and it stays. The owner's admin is a full data administrator for
    dev and prod. That matches the TOMs ("administrative access only for the provider, with multi-factor
    sign-in"). It also means that one account's MFA protects all pilot data.
- **The inbox reloads `/me` on every 2-second poll** while documents are processing. This dates from M1 and costs
  little; noted as a follow-up.

## For interviews

**Say it in 6 sentences:**
1. "Before the first pilot users, I added what GDPR and German law expect: an Impressum, a privacy policy, terms
   with a data processing agreement, and self-service export and deletion."
2. "Deletion is one database transaction that cascades through the organisation, and the files go afterwards; a
   sweep removes any files left behind, capped so a bug can't wipe everything."
3. "The sign-in accounts live in a separate Entra External ID tenant, so I chose an owner script over giving the app
   a user-delete permission across tenants."
4. "Users must accept the current terms before they can touch documents, but they can always export or delete:
   nobody is locked in by changed terms."
5. "My name and address appear on the public Impressum but never in the public repository: they flow from GitHub
   secrets through Terraform into the app's settings."
6. "The legal texts are drafts I wrote from the legal checklists, and I list the open points that need a
   professional check, like training on pilot invoices."

**Likely questions and good answers:**
- **Why not soft delete with an undo?** Art. 17 asks for erasure "without undue delay". A typed confirmation and
  an export reminder protect against mistakes. Backups and blob soft delete still hold data for 7 days, and the
  privacy policy says so.
- **How do you know nothing is left?** A test checks every table and the blob prefix after deletion, and another
  user's data is untouched. On dev, a walkthrough with read-backs checks the same.
- **Why is the AVV part of the terms?** Art. 28 (9) allows electronic form. One click concludes it, and pilot users
  are businesses whose invoices name third parties.
- **Why no cookie banner?** Nothing is stored that isn't strictly necessary: the language the user picked, and the
  sign-in session in session storage. That is exactly the exception in § 25 (2) no. 2 TDDDG.

## Claims audit (end of M5b)

Every M5b claim in this file, ADR-0027, `docs/legal/`, the legal texts and the README:

| # | Claim | Status | Evidence |
|---|---|---|---|
| 1 | The export holds every original unchanged, `data.json` with everything stored, and an explanation | ✅ confirmed | tests; dev walkthrough step 3 (SHA-256 identical) |
| 2 | Deleting the account removes the user's organisation with all its rows, at once | ✅ confirmed | tests; dev walkthrough step 5 (0 rows, delete counters) |
| 3 | The files go right after the database commit | ✅ confirmed, with a caveat | `202 Accepted` for both blobs in the same second; not listed directly (the owner has no blob data role) |
| 4 | The sweep removes leftover blob folders, at most 10 per run | ⚠️ tests only | `tests/test_account.py` (12 → 10, 2, 0). Nothing was left over on dev to exercise it |
| 5 | Sign-in accounts are deleted by the owner script, also from the recycle bin | ✅ confirmed | dev walkthrough step 6 (Graph 404 for both) |
| 6 | The audit log keeps IDs only and outlives the deleted organisation | ✅ confirmed | dev walkthrough step 5 |
| 7 | Organisation routes need the current terms; `/me` stays open | ✅ confirmed | tests; the new dev account met the card first (`user.created`, then `terms.accepted` 8 s later) |
| 8 | Existing accounts see the card once after the terms are introduced | ✅ confirmed on dev | the owner's existing dev account met the card at its next sign-in and accepted it (2026-12-04 07:59 UTC, one `terms.accepted`); later visits went straight to the inbox. On prod the same happens at the owner's next sign-in |
| 9 | Research consent: optional, unticked, revocable, recorded with version and time, every change audited | ✅ confirmed | tests (unticked by default: `TermsGate.test.tsx`); dev walkthrough steps 1 and 4 |
| 10 | No file names or invoice content in telemetry, also for export and deletion | ✅ confirmed | test; 0 hits in 1,929 dev rows |
| 11 | IP addresses are masked when stored | ✅ confirmed | `ClientIP = 0.0.0.0` in 896 of 896 dev and 127 of 127 prod request rows (7 days) |
| 12 | No cookie or storage beyond what is strictly necessary, so no banner | ✅ confirmed technically; the legal reading is § 25 (2) no. 2 TDDDG | no `Set-Cookie` on `/`, `/impressum`, `/datenschutz` or `/settings` (prod); MSAL uses `sessionStorage`; the `locale` cookie is set only when a language is chosen |
| 13 | The Impressum details are public on the site but never in git | ✅ confirmed | prod Impressum shows all three; 0 matches for the street, postcode or email in every commit (`git log --all -p`) |
| 14 | After deletion, data remains up to 7 days in backups and blob soft delete | ✅ confirmed | `backup_retention_days = 7` (`infra/shared/main.tf`), `delete_retention_policy { days = 7 }` (`infra/environment/main.tf`) |
| 15 | No new Azure resource, about €0 | ✅ confirmed | the PR #25 infrastructure diff adds three settings to `web` and nothing else; the walkthrough's AI reading cost cents |
| 16 | Only the owner script's role may read `signin_deletions`, nothing else | ❌ wrong, removed | the owner's admin can read and write every table (Found while verifying); the Technical table was corrected |
| 17 | The legal texts are careful drafts, not legal advice | caveat, stated | `docs/legal/README.md` lists the open points |
