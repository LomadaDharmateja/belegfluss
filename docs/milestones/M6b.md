# M6b — Emails out: a daily note, the accountant's monthly link

> **Status: ✅ done on dev (2026-12-07); prod sends from M10, with the custom domain.**
> - **Built in:** PR [#38](https://github.com/LomadaDharmateja/belegfluss/pull/38).
> - **Fixed while verifying:** [#39](https://github.com/LomadaDharmateja/belegfluss/pull/39) (the link pages),
>   [#40](https://github.com/LomadaDharmateja/belegfluss/pull/40) (a flaky release gate),
>   [#41](https://github.com/LomadaDharmateja/belegfluss/pull/41) (the stop page's wording), and the PR that adds
>   this file.
> - **Decision:** [ADR-0032](../decisions/0032-email-out-azure-communication-services.md).
> - **Runbook:** [emails from Belegfluss](../runbooks/email-out.md).
> - **Prod:** the email resources exist, and sending is off. It goes on in M10, once the mail domain is bound and
>   emails come from it instead of Azure's unbranded test sender.

## Like I'm 10

- **The note:** Belegfluss can now write to you. When new invoices need your check, you get one short email in the
  morning: "2 new documents need your check". It never tells what is in them, just how many, and a link.
- **The accountant's link:** once a month, your accountant gets a link to last month's approved invoices. They click
  it and download one ZIP file. No account, no password. After 14 days the link stops working, and you can stop it
  sooner.
- **Asking first:** before any email goes to an address, that address gets a "Did you really want this?" email.
  Nothing else comes until someone clicks yes.
- **Stopping:** every note and every monthly link has a "stop" link at the bottom.

## Technical

### The decisions (owner, 2026-12-07)

| Decision | Chosen | Not chosen |
|---|---|---|
| Who sends | **the API and the sweep job, with Azure Communication Services (ACS),** signed in as the app's managed identity, with a custom role that can only send | n8n (one more hop, its 90 s cold start, and its own way to sign in); Mailgun (needs the domain and a key) |
| The accountant | **a monthly link,** valid 14 days; the ZIP is built when it is downloaded | ZIP attachments (invoices would sit in mailboxes, and size limits); weekly |
| Sender until M10 | **Azure's managed domain** (`DoNotReply@<guid>.azurecomm.net`): free, works today | a custom domain now (the domain is bound in M10) |
| Link tokens | **in the URL fragment (`#`),** then POSTed in the body | in the path or query (request logs keep URLs) |

### How it works

```
Settings (an address) → PUT /orgs/{id}/email/{kind} → ACS: a confirmation email (double opt-in)
the person clicks → /email/confirm#<token> → POST /public/email/confirm → "On"
sweep job (every 15 min) → notify.run_due → ACS → the daily note / last month's link
accountant → /download#<token> → POST /public/exports/info, then /public/exports/download → ZIP
```

| Piece | Where | What it does |
|---|---|---|
| Settings | `routes/email.py`, `EmailOut.tsx`, `EmailOutSection.tsx` | per member: "Notes for you"; per organisation: "Your accountant". Pending or confirmed, send again, change, turn off; the last link with its download count. Hidden when sending is off |
| Sending | `mail.py` | `AcsSender` (the SDK with the app identity, 60 s timeout, status must be "Succeeded"); `FolderSender` writes `.eml` files for local development. The texts in German and English, plain text and simple HTML, in one module |
| What is due | `notify.py`, called by `sweep.py` | the note from 07:00 Berlin, at most once a day, only for documents that newly need a check; last month's link once per organisation, retried with a new token at most 3 times. Each send is recorded before it goes out, so a retry never sends twice |
| Public pages | `LinkAction.tsx`, `AccountantDownload.tsx`; `routes/public.py` | read the token from the fragment, remove it from the address bar, POST it. Every bad token gets the same 404 |
| Data | `EmailRecipient`, `ExportLink`; migration `20261207_9e2a6c1f4b70` | the address, language, confirmation (hash), stop token, last note; per link the period, expiry, attempts, downloads, revocation. Deleted with the organisation or user |
| The ZIP | `export.collect` | the same query and ZIP as the Settings export (ADR-0009), now shared by both routes |
| Abuse limits | `routes/email.py` | confirmation emails: 3 per organisation and 20 in total per day. Unconfirmed addresses are deleted after 30 days |
| Infrastructure | `infra/environment/email.tf`, `infra/shared/main.tf`, `infra/bootstrap/main.tf` | the Email Communication Service with its managed domain (tracking off), the Communication Service, both in data location Europe; the custom role "Belegfluss email sender" (`CommunicationServices/Read`, `CommunicationServices/Write`, `EmailServices/write`); `EMAIL_OUT_ENABLED` per environment |
| Legal | `src/legal/Privacy*.tsx` | the privacy policy's "Emails from Belegfluss", ACS among the recipients, and how long things are kept. The terms are unchanged: the AVV already names Microsoft Azure |

### Results (evidence)

| Check | Result | Evidence |
|---|---|---|
| API tests | 352 passed, 10 skipped on the release of `dc46232`; `test_email_out.py` has 24 test functions now (2 added after the dev check) | CI `api / test`; local runs 2026-12-07 |
| Web tests | 87 unit tests (12 for M6b) and 8 Playwright tests | CI `web / test`, PR #41 |
| Workflow tests (M6a) | 9 passed after the flaky wait was fixed | PR #40 |
| Dev check | every step passed, after three fixes (below) | 2026-12-07, read-backs below |
| Resources read back | dev and prod: data location Europe, engagement tracking disabled; the dev API has the three email settings, the prod API none | `az resource show`, `az containerapp show`, 2026-12-07 |
| Prod | released with the owner's approval; sending off | release runs `47762164334` and `47862200596` |
| Cost | Email: €0.0002 so far | Cost Management, 2026-12-07 ([COSTS](../COSTS.md)) |

### The dev check (2026-12-07)

The owner's own Gmail address was used for both parts, because the check needed a mailbox the owner reads. Only an
official test PDF and data already on dev were used. The owner gave Claude permission to do the clicks and read the
Belegfluss emails.

1. **Notes for you:**
   - The confirmation arrived from `DoNotReply@<guid>.azurecomm.net`, **in Gmail's spam folder.**
   - **The first click failed:** the page said "no longer valid" without calling the API (fixed in #39, below).
   - **After the fix,** the same unused link: "Thank you: the address is confirmed." Settings: "On: …".
2. **Your accountant:**
   - Saving the address took about 12 s, because the API sends the email before it answers. `PUT` answered 202.
   - The confirmation, in spam again, names the business and says what will come.
   - Clicking it: exactly one `POST /public/email/confirm`, 204, and the token gone from the address bar.
3. **The daily note:**
   - `official-002.pdf` was uploaded and read by the AI, so it needs a person's check (ADR-0006).
   - The sweep was started by hand at 17:26 Berlin.
   - **The note:** "1 new document needs your check. In total, 6 documents are waiting for your check." The inbox
     had 5 "Please check" and 1 "Failed", so 6 is right.
   - The note had only counts, a link to the app and an unsubscribe link.
4. **The monthly link:**
   - **The same sweep sent November's link:** "1 document … valid until 21 December 2026".
   - **The download page:** the business, November 2026, 1 document, the expiry. `POST /public/exports/download`
     answered 200.
   - **The ZIP:** the approved `invoice_cii.xml` under its export name, plus `summary.csv` with 1 row.
   - **Compared with the Settings export for 1–30 November:** the same names and contents. The bytes differ only by
     the times stored in the ZIP.
   - **Settings:** "November 2026, downloaded once. Sent on Dec 7, 2026, valid until Dec 21, 2026."
5. **A second sweep sent nothing:** still one note and one link.
6. **The stop link in the note:** the page said it was done, and "Notes for you" was off.
   - **The accountant,** with the same address, stayed on, as designed: the page's wording was wrong (fixed in #41).
7. **Turning the accountant off:** `DELETE` answered 204. Settings: "No longer valid".
   - **Reopening the November link:** `POST /public/exports/info` answered 404. The page said "This link is no longer
     valid. Please ask the business for a new one."
8. **Logs, all tables, the last 6 hours:**
   - **0 rows** contained the address, the business name, or a link with `#`.
   - **"token" appeared only in:**
     - SQL text (column names, with `%(name)s` placeholders for every value)
     - managed-identity token calls
     - an n8n start-up warning
     - a span name
   - **Every public request was logged by path only,** with no query string and no fragment.

### Found while verifying

1. **The link pages lost their token** (#39).
   - **What happened:** the confirm page said "no longer valid" and never called the API.
   - **Cause:** `AuthProvider` renders the page without `MsalProvider` during hydration and inside it afterwards, so
     React mounts the page twice. The first copy took the token out of the address bar; the second found none.
   - **Fix:** the token is taken once per page load and kept in a module-level map, and each action runs once per
     token.
   - **Regression test first:** `LinkAction.test.tsx` mounts the page twice and expects one call.
   - **Lesson:** a page that consumes something from the URL must survive being mounted twice.
2. **A flaky release gate** (#40).
   - **What happened:** the release for #39 stopped at `automation / workflows`, with all 8 n8n tests getting "Cannot
     POST /webhook/inbound-email" (404).
   - **Cause:** the fixture's wait ended on n8n's first answer that wasn't 404, which can come while n8n is still
     starting.
   - **Fix:** wait for the workflow's own answer to an unsigned post (406). A regression test feeds 503, 404, 406
     and expects 3 tries.
3. **The stop page promised too much** (#41).
   - **What happened:** with one address for both parts, the page said "this address gets no more emails from
     Belegfluss". In fact only the notes stopped, which is the design: an accountant with several clients shouldn't
     lose all of them with one click.
   - **Fix:** "Done: you'll get no more of these emails from Belegfluss." Two API tests pin the behaviour per kind,
     and the accountant's stop link ends the open link too.
   - **The privacy policy** said every email has a stop link, but confirmation emails have none by design (nothing
     else is sent until confirmed). Now it says every note and every monthly link has one.
4. **Every email landed in Gmail's spam folder:** both confirmations, the note and the link.
   - The ADR expected this for the managed domain.
   - A custom domain with SPF and DKIM (M10) is the fix that's available. Even then, inbox placement can't be
     promised.
5. **"From the 1st" means "from the 1st on":**
   - The link for the previous month goes out at the first sweep after 07:00 on or after the 1st, if none was sent
     yet.
   - **So an accountant confirmed mid-month gets last month's link at once,** as happened on 7 December.
   - Settings says "On the 1st of each month", which is the usual case. The runbook now states the rule.

## For interviews

**Say it in 7 sentences:**
1. "Belegfluss now emails people: a daily 'documents need your check' note, and a monthly download link for the
   accountant."
2. "It sends through Azure Communication Services without any key. The app's managed identity has a custom role
   with exactly the three permissions sending needs, not the built-in role that can read and regenerate the keys."
3. "Every address is confirmed by double opt-in, confirmation emails are capped per organisation and per day, and
   addresses never confirmed are deleted after 30 days, so the app can't be used to spam strangers."
4. "The accountant's link puts its token in the URL fragment, which browsers never send to a server. The page posts
   it in the request body, so tokens can't end up in request logs, and the download and confirmation tokens are
   stored only as hashes."
5. "The scheduled part reuses the existing sweep job. It records each send before sending, so a crash or a retry
   never sends twice."
6. "Verifying on dev with my own mailbox found three bugs the tests had missed. The worst was a React double mount
   that made the link pages throw away their token before using it."
7. "Every email landed in spam with Azure's test sender, which is why prod only starts sending once my own domain is
   bound with SPF and DKIM."

**Likely questions and good answers:**
- **Why not attach the ZIP to the email?**
  - Invoices would then sit in mailboxes indefinitely and pass through the mail provider.
  - Attachments have size limits.
  - A link can be revoked, expires, and every download is audited.
- **Isn't a link without a password risky?**
  - It is a 128-bit random token, valid 14 days, revocable at once, and stored hashed.
  - It is never in a URL a server sees.
  - The trade-off is the same as a "share link" in any cloud drive, and it is stated in the privacy policy.
- **How do you avoid sending the same note twice?**
  - The send is recorded and committed before the email goes out.
  - A failure after that loses one note rather than duplicating it. For a daily reminder, that's the better side to
    fail on.
  - Monthly links are retried with a new token, at most 3 times.
- **Why ACS rather than SendGrid or Mailgun?**
  - It signs in with Entra ID, so no key exists.
  - Microsoft is already the processor for everything else.
  - It costs €0.0002 per email with no monthly fee.
- **How did you test the 07:00 Berlin rule?** With frozen times in winter (UTC+1) and summer (UTC+2). The rule
  works on local time, so the changeover days need no special case; they aren't tested separately.
- **What did the dev check catch that unit tests didn't?**
  - The double mount: the unit tests rendered the page once.
  - A wording that was true for each kind of email alone, but not for one address used for both.

## Claims audit (end of M6b)

Every M6b claim in this file, ADR-0032, the runbook, COSTS, ARCHITECTURE, the privacy policy, the Settings text and
the email texts:

| # | Claim | Status | Evidence |
|---|---|---|---|
| 1 | Nothing but the confirmation is sent to an address until it is confirmed (double opt-in) | ✅ confirmed | tests (`…pending_and_is_confirmed_by_its_link`, `no_note_before_confirmation`); dev steps 1–2 |
| 2 | A confirmation link is valid 7 days | ⚠️ tests only | `…confirmation_link_expires_after_seven_days` |
| 3 | Confirmation emails are capped: 3 per organisation and 20 in total per day | ⚠️ tests only | `…capped_per_organisation` |
| 4 | Addresses never confirmed are deleted after 30 days | ⚠️ tests only | `…never_confirmed_are_deleted_after_30_days`; the sweep runs on dev, but no address is old enough yet |
| 5 | The note comes from 07:00 Berlin, at most once a day | ✅ with a caveat | tests in winter and summer time; dev steps 3 and 5. The changeover days aren't tested separately |
| 6 | The note counts only documents that newly need a check | ✅ confirmed | `…only_counts_documents_that_newly_need_a_check`; dev step 3 (1 new of 6) |
| 7 | The note holds counts and links only, no invoice details | ✅ confirmed | dev step 3 (the email's text); `mail.note` |
| 8 | The accountant gets last month's link on the 1st, once per month | ✅ with a caveat | `…gets_last_months_link_once`; dev steps 4–5. **Caveat:** it goes out at the first sweep on or after the 1st, so an accountant confirmed mid-month gets it at once (above, 5) |
| 9 | No link for a month without approved documents | ⚠️ tests only | `…no_link_for_a_month_without_approved_documents` |
| 10 | The link is valid 14 days | ✅ confirmed | dev step 4 (sent 7 December, valid until 21 December); expiry in `…all_answer_404` |
| 11 | Turning the accountant off ends the link at once | ✅ confirmed | `…all_answer_404`; dev step 7 |
| 12 | The accountant's stop link ends the link too | ⚠️ tests only | `…accountants_stop_link_also_ends_the_open_link` (added during this audit) |
| 13 | The link gives the same ZIP as the Settings export | ✅ with a caveat | test; dev step 4. **Caveat:** the same files and contents, not the same bytes (the ZIP stores its build time) |
| 14 | A link that fails to send is retried with a new token, at most 3 times | ⚠️ tests only | `…retried_at_most_three_times` |
| 15 | Tokens never reach a server URL; every bad token gets the same 404 | ✅ confirmed | dev step 8 (paths only); dev step 7; test `…all_answer_404` |
| 16 | Confirmation and download tokens are stored only as SHA-256 | ✅ confirmed | the models; the logged SQL has only `confirm_token_hash` and `token_hash` columns |
| 17 | Sending needs no key: a custom role with three permissions | ✅ confirmed | the spike sent with the custom role only (202); the app identity sends with it on dev |
| 18 | Data location Europe; no open or click tracking | ✅ confirmed | read back on dev and prod (above) |
| 19 | The managed domain allows 10 emails an hour per subscription | caveat, stated | Microsoft's service limits (ADR-0032); not tested, to stay well inside it |
| 20 | Emails may land in spam until the custom domain | ✅ confirmed | every dev email landed in Gmail's spam folder |
| 21 | Logs never contain addresses, tokens or business names | ✅ confirmed | `…nothing_identifying_is_logged_or_audited`; dev step 8 |
| 22 | The account export lists the addresses without tokens, and deletion removes them | ⚠️ tests only | `…account_export_holds_the_addresses_and_deletion_removes_them` |
| 23 | Every note and every monthly link has a stop link; it ends only that kind | ✅ confirmed | dev steps 3, 4 and 6; `…ends_only_its_own_kind_of_email`. **Was wrong** on the stop page and in the privacy policy, fixed in #41 |
| 24 | About €0: no fixed fee, €0.0002 per email | ✅ confirmed | Cost Management: Email €0.0002 so far; no fixed charge |
| 25 | Prod: the resources exist, sending is off until M10 | ✅ confirmed | the prod API has no email settings (read back); the release passed on prod |
| 26 | Sending from the custom domain, and the 100-an-hour limit | ⏳ open (M10) | needs the domain; runbook §3 |
