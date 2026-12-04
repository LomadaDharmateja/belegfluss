# ADR-0028: The pilot: onboarding without interviews, measurement from the app's own data

- **Status:** Accepted (2026-12-04; decisions 1 and 2 by the owner)
- **Date:** 2026-12-04
- **Milestone:** M5c

## Context

- **M5c is the pilot.** Its acceptance criteria (PLAN.md):
  - at least 3 real users have processed real invoices, with consent
  - uptime, usage and incidents are reported **from dashboards and logs**, with no invented numbers
- **Since M5b, prod is ready for real users:** legal pages, terms with the AVV, export and account deletion
  (ADR-0027).
- **Three gaps remained:**
  - **Measurement:** no way to count pilot use honestly. The owner's own accounts and test uploads would count as
    "users".
  - **First contact:** a new user sees an empty inbox and has to trust it with a real invoice first.
  - **A wrong upload** could only be removed by emailing the owner.
- **The problem interviews were deferred before M1** (PLAN.md, P2), to happen "before M5". They haven't happened.

## Decisions

### Made by the owner (2026-12-04)

1. **Onboarding only, no problem interviews.**
   - **Consequence:** risks U1 (not enough users) and U2 (the problem isn't painful enough) stay open.
   - **The weaker option, and that is recorded here.** The interviews were the planned check against building
     something nobody needs.
   - **Cheap substitutes:**
     - week-2 return, measured from the data (decision 4)
     - a 5-question follow-up message after two weeks, about past behaviour
     - an anonymous summary in `docs/research/pilot-feedback.md`
2. **Keep the Azure address.**
   - **Why:** pilot users come from the owner's network and trust the owner, not the URL, and it costs €0.
   - **Revisit** if a pilot user hesitates.
   - **Not chosen:** a domain (about €1–15 a year, possibly €4 a month to keep `web` warm for certificate
     renewal).

### How it is built

3. **Delete one document: the file first, then the rows.**
   - **The route:** `DELETE /orgs/{org_id}/documents/{document_id}`, audited `document.deleted` with IDs only.
   - **The order is the opposite of account deletion (ADR-0027)**, deliberately:
     - The sweep removes only the blob folders of **deleted organisations**. Inside a live organisation, nothing
       would ever remove an original whose deletion failed after the rows were gone.
     - So the file goes first. If that fails, the API answers 503 `document.delete_failed`, nothing is deleted, and
       the user retries.
     - If the rows then fail, the document stays visible without its file, and deleting it again finishes the job.
   - **One file per document:** blobs are content-addressed and `(org_id, sha256)` is unique, so a document's file is
     its own.
   - **A re-upload of the same file during the deletion** is reported as a duplicate of the document being deleted;
     uploading it again afterwards works.
   - **Any status may be deleted,** approved included. The UI names the 8-year retention duty.
   - **The privacy policy says** "you delete single documents yourself". It now has its own date
     (`PRIVACY_VERSION`), so text changes there don't make everyone accept the terms again.
4. **The pilot report is a read-only owner script:** `scripts/pilot/report.sql` via
   `scripts/azure/pilot-report.ps1`.
   - **What it prints:** aggregates only.
     - accounts
     - real documents by kind and status
     - **organisations that processed a real document** (the acceptance criterion)
     - organisations that approved one
     - week-2 return, and activity per ISO week
     - exports
     - failures by reason code
     - AI corrections
   - **Never in the output:** names, file names, amounts, or a row about one organisation.
   - **The session is read-only** (`default_transaction_read_only`).
   - **Left out:**
     - the owner's accounts, by sign-in object ID (`-ExcludeObjectIds`)
     - the samples, by SHA-256 (decision 5)
   - **Tested** against real rows (`tests/test_pilot_report.py`). Two deliberate bugs, the samples counted and
     non-consenting corrections counted, each made a test fail.
   - **Not chosen:**
     - an admin page in the app: a new role, and more attack surface on a public app
     - a Container Apps job: more infrastructure for a weekly query
5. **"Try with sample invoices" in an empty inbox:**
   - **The files:** one official XRechnung (KoSIT test suite `01.21a`, Apache-2.0) and one synthetic PDF, both in
     `apps/web/public/samples/`.
   - **Uploaded byte for byte,** so the report recognises them. `.gitattributes` keeps the files byte-exact, and a
     test checks the report's hashes against the files.
6. **AI accuracy on real invoices comes from corrections, with research consent only.**
   - **The measure:** for approved AI-read documents, how many had a field changed by the person before approving,
     shown as "x of n".
   - **Why consent only:** the research consent reads "measure and improve reading accuracy" (ADR-0027), so only
     consenting accounts count.
   - **An upper bound:** a field approved without checking counts as right.
7. **Uptime at €0:**
   - **Reported as:** the success rate of real API requests plus the 6-hourly probe's history.
   - **The probe is sparse:** GitHub ran only 1 of about 3 scheduled runs on 2026-12-03/04, so it is a smoke alarm,
     not a measurement.
   - **Not chosen:**
     - an availability test every 15 minutes: €1–4 a month, and it keeps the scale-to-zero apps awake beyond the
       free compute grant
     - external 5-minute monitors: the apps would never scale to zero
8. **The pages ask `/me` once,** then poll only the document list or detail. A `403 terms.required` during polling
   brings the terms card back. Before, `/me` was called on every 2-second poll, since M1.

## Consequences

**Good:**
- **The acceptance criterion is one row** of a tested, read-only report, so the numbers aren't hand-counted.
- **A new user can try Belegfluss in one click,** without anything real.
- **Wrong uploads are removed by the user,** at once.
- **Accuracy on real invoices is measured** without new tracking, from data the review step already keeps, and only
  with consent.
- **€0 a month.** Tokens: about $0.005 per new user for the sample PDF.

**Watch:**
- **U1/U2 stay open.** Week-2 return and a 5-question follow-up are weak substitutes for interviews.
- **The workbook's weekly panels count samples and the owner too,** because telemetry has no hash. The report is the
  exact count.
- **Small numbers:** the reports go into a public repository. They hold totals only, but with 3–5 users even a total
  can hint at one person (e.g. "research consent: 1"). Keep the published reports to the acceptance rows and totals.
- **The probe's gaps:** the uptime figure is request success, not a measured SLA.
