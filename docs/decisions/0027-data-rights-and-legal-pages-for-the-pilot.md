# ADR-0027: Data rights and legal pages for the pilot

- **Status:** Accepted (2026-12-03, with the owner: the four decisions below)
- **Date:** 2026-12-03
- **Milestone:** M5b

## Context

Prod has been live since 2026-12-03 (M4b). Before real users, the brief (CLAUDE.md §9) and the law need:
- **an Impressum:** § 5 DDG names the provider's name, a postal address and an email address
  ([gesetze-im-internet.de](https://www.gesetze-im-internet.de/ddg/__5.html))
- **a privacy policy:** the information listed in Art. 13 GDPR
- **an agreement for the business partners' data in the users' invoices:** Belegfluss processes that data on the
  users' behalf, so it needs a data processing agreement (Art. 28 GDPR, in electronic form allowed by
  Art. 28 (9))
- **self-service access, portability and erasure** (Art. 15, 17, 20 GDPR)
- **consent before anything is stored on the device that isn't strictly necessary** (§ 25 TDDDG,
  [gesetze-im-internet.de](https://www.gesetze-im-internet.de/ttdsg/__25.html))

What already existed:
- an accountant export of approved documents (ADR-0009)
- an audit log with IDs only
- tenancy by organisation, with database cascades (ADR-0013)
- one personal organisation per user
- no invitations

## Decisions

### Made by the owner (2026-12-03)

1. **Impressum with the owner's own postal address.**
   - The page reads name, address and email **at runtime** from settings: GitHub environment secrets →
     Terraform `sensitive` variables → the `web` app's settings, set by `scripts/azure/impressum.ps1`.
   - They are public on the website but never in git.
   - The alternative, a paid address service at about €5–15 a month, was not chosen.
2. **Sign-in accounts are deleted by an owner script,** not by the app.
   - **Why the app can't:** the email address and display name live in the Entra External ID tenant, where the
     app has no rights. Giving it rights would mean a cross-tenant federated credential with a user-delete
     permission.
   - **Not chosen:** that automation. It is a powerful permission inside the app, and it isn't verified for
     External ID tenants.
   - **Instead:** the app writes a `signin_deletions` row, and `scripts/azure/signin-deletions.ps1` deletes the
     account (also from the recycle bin) and then the row.
   - The privacy policy promises this within 30 days.
3. **No browser telemetry.** Only strictly necessary storage remains:
   - the `locale` cookie, set when the user chooses a language
   - the sign-in session in `sessionStorage`

   So no consent banner is needed (§ 25 (2) no. 2 TDDDG). Errors inside the browser are seen through feedback
   only.
4. **An optional research consent,** unticked by default and revocable at any time:
   - **The text:** "Belegfluss may use my documents and corrections to measure and improve reading accuracy".
   - **Recorded:** with its text version and time, and every grant or withdrawal in the audit log.

### How it is built

5. **Account deletion runs in this order: database first, then blobs, with the sweep as a safety net.**
   - **One transaction:**
     - delete every organisation where the user is the only member (the database cascades to documents,
       invoices, findings, reviews and that organisation's audit log)
     - the user's other memberships go with the user
     - add the `signin_deletions` row
     - delete the user
     - audit `user.deleted` and `org.deleted` with IDs only and no organisation, so they outlive it
   - **After the commit:** delete `orgs/<org_id>/` in Blob storage.
   - **The sweep** (worker loop and the scheduled job) removes blob folders whose organisation no longer exists.
     That covers a failed blob deletion and an upload that raced the deletion. It removes at most 10 folders per
     run as a guard against a bug that sees every organisation as deleted; blob soft delete (7 days) still allows
     recovery.
   - **Not chosen:** blobs first. A failure halfway leaves an account with missing files.
   - **Not chosen:** a "deleting" state with a background job. More code for a pilot.
6. **Immediate hard delete,** not a grace period with undo.
   - The UI asks the user to type a word, reminds them to export first, and names the 8-year retention duty
     (§ 14b UStG, § 147 AO).
   - The API requires `{"confirm": "DELETE"}` against accidental calls.
7. **One action, "delete my account", instead of a separate "delete my organisation".** Every user has exactly one
   organisation of their own, and nothing can be shared yet. `account.delete_org` stays separate for when
   invitations come.
8. **Export (`GET /me/export`):** a synchronous ZIP with
   - every original, unchanged
   - `data.json`, with everything stored about the user and their organisations
   - `LIESMICH.txt` and `README.txt`, explaining the files

   It uses the accountant export's limits: 500 documents and 200 MB; a larger export is available on request.
   **Not chosen:** an export job with a download link, which needs a user delegation SAS. That is more parts than a
   pilot needs.
9. **The terms gate.**
   - **Organisation routes** answer `403 terms.required` until the user has accepted the current version
     (`legal.TERMS_VERSION`, a date).
   - **The user's own routes** (`/me`: accept, consent, export, delete) never need it. Someone who rejects changed
     terms can still leave with their data.
   - **A new date** brings the acceptance card back for everyone.
   - **The AVV is part of the terms,** accepted with one required box. The research consent is a separate,
     optional box.
10. **Legal texts:** written for Belegfluss from the checklists of Art. 13 and Art. 28 (3) GDPR and § 5 DDG,
    naming exactly our processors, locations and retention periods.
    - German is binding; English is a translation.
    - They are TSX components (`apps/web/src/legal/`), with no Markdown renderer added.
    - They are **careful drafts, not legal advice**: the owner reviews them, and a professional check is
      recommended before the pilot grows. The open points are in [docs/legal/README.md](../legal/README.md).

## Consequences

**Good:**
- **A pilot user can do everything themselves:** read who runs Belegfluss and what happens to the data, accept the
  terms, download everything, and delete everything.
- **Tested:**
  - export completeness and isolation
  - deletion of rows and blobs
  - the terms gate, consent, and the sweep's cleanup with its cap
  - a job for a deleted document ending quietly
  - no file name in the export and delete telemetry
- **No new Azure resource, about €0.**

**Watch:**
- **After deletion, data remains up to 7 days** in database backups and blob soft delete. The privacy policy says
  so.
- **The owner script is a manual promise:** "within 30 days". The data requests runbook sets a two-week rhythm.
- **The research consent covers the user's own data.** For third parties' data in those invoices, the privacy
  policy relies on a legitimate interest, limited to consenting accounts. This is the point most worth a
  professional check before any training on pilot data (M7).
- **Synchronous export** is limited to 500 documents and 200 MB.
- **Single documents can't be deleted in the app yet,** only on request by email. A small follow-up, if the pilot
  asks for it.
