# M5b — Ready for real users: data rights, terms with AVV, legal pages

> **Status:** built and merged (PR [#25](https://github.com/LomadaDharmateja/belegfluss/pull/25), 2026-12-03);
> verification on dev and prod below. Decision: [ADR-0027](../decisions/0027-data-rights-and-legal-pages-for-the-pilot.md).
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
| Sign-in accounts | `scripts/azure/signin-deletions.ps1` | reads the requests (`azure_pg_admin` may read and delete only that table), deletes in Graph including the recycle bin, removes the row |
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
| Dev release | *pending* | deploy run for PR #25 |
| Dev walkthrough (second account) | *pending* | |
| Prod | *pending* | |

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

*Filled in after the dev and prod verification.*
