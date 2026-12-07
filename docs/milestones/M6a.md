# M6a — Invoices by email: a forwarding address, n8n, Key Vault

> **Status: ✅ done on dev (2026-12-07); the real-email test moves to M10.**
> - **Built in:** PR [#30](https://github.com/LomadaDharmateja/belegfluss/pull/30).
> - **Fixed while verifying:** [#31](https://github.com/LomadaDharmateja/belegfluss/pull/31),
>   [#32](https://github.com/LomadaDharmateja/belegfluss/pull/32), and the PR that adds this file.
> - **Decisions:**
>   - [ADR-0029](../decisions/0029-build-before-recruiting-pilot-paused.md): build first, recruit later
>   - [ADR-0030](../decisions/0030-n8n-headless-workflows-from-git-key-vault.md): n8n, Key Vault
>   - [ADR-0031](../decisions/0031-inbound-email-forwarding-address.md): addresses, checks
> - **Runbook:** [inbound email](../runbooks/inbound-email.md).
> - **The mail domain** is bought by the owner and bound in M10, before the public launch. Until then no real email
>   can arrive, and n8n is switched off on prod.

## Like I'm 10

- **The address:** every Belegfluss inbox can get its own secret email address. When an invoice arrives in your
  normal mailbox, you forward it to that address, and a minute later it sits in Belegfluss, already checked.
- **Who carries it:**
  1. A post office (Mailgun) receives the letter.
  2. A sorting robot (n8n) takes out the attachments.
  3. Belegfluss checks each attachment and files it.
- **What isn't kept:** the letter itself (who sent it, the subject, the text). Only the attachments and a count of
  how many arrived.
- **Sending the same letter twice** doesn't give you two invoices.
- **A fake letter** with a forged stamp is thrown away.

## Technical

### The decisions (owner, 2026-12-07)

| Decision | Chosen | Not chosen |
|---|---|---|
| How invoices arrive | forwarding to a **per-organisation secret address** | reading the user's mailbox (OAuth: intrusive, and n8n's licence forbids collecting users' credentials); a shared Gmail inbox (US, no DPA); uploading `.eml` files (manual) |
| Mail service | **Mailgun Free, EU region**: 1 route, 100 emails a day, data centre in Belgium | Azure Communication Services (can't receive email); a self-run mail server |
| Workflow engine | **n8n, headless**: workflows from git baked into the image, scales to zero | n8n always on (about €4–6 a month per environment); Azure Logic Apps (not the n8n skill the job postings ask for) |
| Secrets | **Key Vault**, the first in the project: the apps read through managed identities; values never pass through Terraform or git | Container Apps secrets set by Terraform (the values would sit in the state) |
| Domain | bought by the owner, **bound in M10** before the launch posts | binding now: it waits until people are invited |
| Milestone split | **M6a email in**, then **M6b email out** (reminders, accountant export) | one large M6 |

### How it works

```
forwarded email → <token>@<mail-domain> → Mailgun EU (MX, one route: forward + stop, no store)
  → POST https://automation.<env>/webhook/inbound-email  (n8n, multipart, Mailgun's signature)
  → per attachment: POST /automation/inbound/documents   (API, Bearer automation key)
  → the same intake as an upload → queue → worker → checked in the inbox
```

| Piece | Where | What it does |
|---|---|---|
| The address | `routes/inbound.py`, `inbound.new_token` | 128 random bits as 26 base32 characters. Shown once; only its SHA-256 is stored. "New address" stops the old one at once |
| The workflow | `automation/n8n/workflows/inbound-email.json` | drops Mailgun's spam; one item per attachment (at most 10, skipping inline images); answers Mailgun 200, 406 (no retry) or 500 (retry) |
| The checks | `routes/automation.py`, `inbound.py` | in order: automation key (401), Mailgun's HMAC and its age (403), the address (404), replay binding of Mailgun's token to one email (403), type and size, small images, duplicates, daily caps of 30 per organisation and 100 in total (429) |
| The shared intake | `intake.py` | one path for uploads and email: store the original, the document row, deduplicate by SHA-256, audit, enqueue |
| What is kept | `InboundEmail`, `InboundDelivery` | per email: the time, a hash of its Message-Id, and the accepted, duplicate and rejected counts (90 days). Delivery tokens for replay protection: 2 days. Never the sender, subject or text |
| The image | `automation/n8n/Dockerfile` | n8n 3.4.4 pinned by digest; workflows imported and published at build time; no editor; no run history kept (erased within about a minute); no telemetry |
| Infrastructure | `infra/environment/automation.tf`, `infra/shared/main.tf` | Key Vault per environment (RBAC); the app `automation` (min 0, max 1, 15-minute cooldown, 0.75 vCPU / 1.5 GiB); its own identity, which may pull its image and read its one secret |
| Keys | `scripts/azure/automation-secrets.ps1` | generates the automation key in the vault, and a test signing key on dev; asks for Mailgun's key with a hidden prompt on prod. Prints no value |
| Web | `EmailInbox.tsx`, `DocumentList.tsx` | Settings → Email inbox (on, new address, off, recent emails with counts); "· by email" in the inbox |
| Legal | `src/legal/`, `docs/legal/` | the privacy policy section "Documents by email"; Mailgun as a sub-processor in the AVV, only if the inbox is used |

### Results (evidence)

| Check | Result | Evidence |
|---|---|---|
| API tests | 330 passed, 9 skipped (the 8 workflow tests, which run in their own job, and 1 live AI test) | CI; local run 2026-12-07 after the fixes |
| Workflow tests (the real image, a real API, simulated Mailgun posts) | 8 passed: once-only arrival, invoices kept and the rest left out, forged and spam refused, unknown address refused, no attachments recorded, at most 10 attachments, **no copy left in n8n** | `test_inbound_workflow.py`, CI job `automation / workflows` |
| Planted bug | n8n always answering 200 made exactly the 3 "refused without retry" tests fail | PROJECT_LOG, 2026-12-07 |
| Web | 75 unit tests (7 new) and 8 Playwright tests | PR #30 CI |
| Export round trip | `scripts/n8n/export-workflows.sh` against a local n8n wrote `inbound-email.json` back with no diff | 2026-12-07, a separate Compose project |
| Dev check | every step passed (below) | 2026-12-07, read-backs below |
| Cold start in Azure | 89.8 s with n8n and the API asleep; 0.4 s warm | dev system log, below |
| Prod | released; Key Vault created; n8n off (no domain) | release run 47740001619 |

### The dev check (2026-12-07)

Simulated emails, signed with the dev test key exactly like Mailgun signs (`scripts/automation/send-test-email.py`).
Only official test invoices and synthetic data were used.

1. **Refusals without an address:**
   - A correct signature to an unknown address → 406. App Insights shows the API's answer: 404
     `inbound.unknown_address`.
   - A wrong signing key → 406, and the API answered 403 `inbound.bad_signature`.
   - **This proves the key chain:** Key Vault → n8n → API. A mismatch would show 401.
2. **The address:** the owner turned the inbox on. Because the sign-in is kept per tab, a second tab used "New
   address" (the owner's Entra session signed it in without typing).
3. **A new invoice** (`invoice_cii.xml`) → 200.
   - It appeared as "XML · by email".
   - About 2 minutes later it was "Checked": the worker and validator start from zero on dev.
   - The KoSIT validator accepted it.
   - The duplicate check flagged BF-DUPLICATE correctly: a synthetic PDF with the same supplier and number was
     already in the inbox.
4. **The same email again** → 200, and no second document. Settings → Recent emails: "1 new invoice, 1 already
   there".
5. **Another email with two files that were already there** → 200, "no new invoice, 2 already there".
6. **A forged signature to the real address** → 406, and it isn't listed under Recent emails.
7. **Logs:** every table of the last hour was searched by substring for the address, sender, subject, Message-Ids and
   file names. The only hits were the validator's start-up lines containing the word "XRechnung".

### Cold start and a mail service that gives up

**The cold start, with n8n and the API both asleep:**

| Step | Time after the post |
|---|---|
| replica scheduled | +3 s |
| image pull (14.6 s), unpacking, container started | +44 s |
| n8n ready | about +60 s |
| the API's own cold start, then the answer | +89.8 s |

**A sender that hangs up after 10 s (`send-test-email.py --timeout 10`):**
- **Both asleep:** nothing is stored. The Container Apps ingress drops the waiting request, but n8n wakes up.
- **n8n awake, API asleep** (the situation at Mailgun's retry): stored (201). n8n finishes after the client hangs up.

**So a cold first delivery costs at worst one Mailgun retry, about 10 minutes, whatever Mailgun's timeout is.**
Recorded in ADR-0030 as a dated update.

### Found while verifying

- **The key script failed on its first real run,** in three ways (PR #31):
  1. `az` is a `.cmd` file on Windows, and `cmd.exe` misread the `(` in `length(@)`, so the role check returned
     nothing and the role was never granted.
  2. A refused lookup counted as "the key exists", so it printed "kept" for keys it hadn't written.
  3. Under `$ErrorActionPreference = "Stop"`, Windows PowerShell 5.1 stops at the first stderr line of a native
     command, even with `2>$null`, so the retry loop couldn't retry.

  **Fixed:** every call checks `$LASTEXITCODE`, queries avoid `( ) |`, and the error preference is relaxed only
  inside the retry helper.
- **n8n's "save no run data" only soft-deletes in 3.4.4.**
  - The whole email (sender, subject, text) and its attachment files stayed in the container until a cleanup that
    waits 1 hour and runs every 15 minutes.
  - **Found by** searching n8n's files after a simulated email. **Fixed** with buffer 0, checked every minute.
  - **Regression test:** `test_n8n_keeps_no_copy_of_an_email`. It failed with 2 runs and 2 files, and passes after
    the fix.
  - **What remains:** fragments of the header fields in unused SQLite pages until the replica stops, at most about
    15 minutes after the last email (legal open point 8).
- **The runbook had the order wrong.** The owner stacks must be applied before the first deploy, because the
  environment stack reads the new identity and creates a Key Vault.
- **A log search with `has_any`** matches whole words only, so it could miss part of an address. The runbook now
  says to search by substring.
- **n8n's image holds its own random encryption key,** generated at build time in `/home/node/.n8n/config`.
  - It protects nothing: the workflows use no stored credentials, and the automation key comes from the environment.
  - The image lives in the private registry.
- **n8n 3.4.4 logs two warnings at start:** it has no Python task runner (our Code nodes are JavaScript), and the
  internal task-runner mode is deprecated. Noted in the runbook for the next update.

## For interviews

**Say it in 7 sentences:**
1. "Users forward invoices to a per-organisation secret address. Mailgun in the EU receives them and posts them to a
   headless n8n, which hands each attachment to my API."
2. "n8n is stateless and runs no editor in the cloud. Its workflows live in git and are baked into the image, so a
   workflow change goes through code review and CI like any other change."
3. "Every check that needs a secret or the database lives in tested Python, not in the workflow: the automation key,
   Mailgun's HMAC signature, replay binding, duplicates by Message-Id and file hash, and daily caps."
4. "The two keys live in Key Vault. The apps read them through managed identities, and the values never pass through
   Terraform state or git."
5. "n8n scales to zero, so it costs nothing at rest. I measured a 90-second cold start and showed that a mail service
   giving up early costs at most one retry, because the retry reaches a warm n8n that finishes the job."
6. "While verifying, I found that n8n's 'save no data' setting only soft-deletes runs. The whole email stayed in the
   container for up to an hour, so I fixed it and added a test that inspects n8n's database after a delivery."
7. "The last step, a real forward from my own mailbox, needs a domain. I scheduled it for launch, and the runbook
   covers it."

**Likely questions and good answers:**
- **Why not let n8n check the signature?**
  - The check needs the signing key and a memory of used tokens, and n8n is stateless with no stored credentials.
  - Keeping it in the API means one tested place, and n8n holds only one secret.
- **What stops someone who learns an address from flooding the inbox?**
  - Daily caps (30 per organisation, 100 in total), so a leaked address can't run up AI costs.
  - The owner can replace the address at once.
  - Mailgun's spam flag is honoured.
- **What happens if your API is down when an email arrives?** n8n answers 500, and Mailgun retries for 8 hours. A
  rejected attachment (not an invoice) gets 200 with a reason, so it isn't retried pointlessly.
- **Why SQLite inside the image instead of Postgres for n8n?**
  - Our Postgres accepts Entra sign-in only, and n8n needs a password.
  - The baked database also makes the cold start skip all imports.
  - One replica is enough, so SQLite's single writer is fine.
- **How do you know the workflow does what the diagram says?** CI builds the real image and sends simulated Mailgun
  posts through it into a real API. A planted bug (always answering 200) made exactly three tests fail.

## Claims audit (end of M6a)

Every M6a claim in this file, ADR-0029 to 0031, the runbook, COSTS, `docs/legal/`, the privacy policy, the terms,
the Settings text and the README:

| # | Claim | Status | Evidence |
|---|---|---|---|
| 1 | Each organisation can get its own address, opt-in, shown once, stored only as a hash | ✅ confirmed | tests (`…shown_once_and_only_its_hash_is_stored`); dev step 2 |
| 2 | A new address or turning the inbox off stops the old address at once | ⚠️ tests only | `…replaces_the_old_one_at_once`, `…turning_the_inbox_off…`. On dev the old address was unknown to me, so not tried |
| 3 | Only attachments become documents (PDF, XML, images), as with an upload | ✅ confirmed | workflow test `…kept_and_the_rest_is_left_out`; dev step 3 |
| 4 | The sender, subject and text of the email are not stored | ✅ with a caveat | API: tests and the dev log search. n8n: erased within about a minute since the fix (test); header fragments stay in unused pages until the replica stops, at most about 15 minutes on Azure (legal open point 8) |
| 5 | The same email never creates duplicate documents | ✅ confirmed | tests; workflow test; dev steps 4 and 5 |
| 6 | Up to 10 attachments per email, 20 MB each; inline images ignored | ✅ with a caveat | workflow tests (12 → 10; inline skipped); 20 MB is the upload limit (`check_upload`). **Caveat:** n8n accepts at most 32 MB per post (`N8N_PAYLOAD_SIZE_MAX`), so a larger email is refused, and Mailgun retries it. Mailgun's own size limit is checked with the account (M10) |
| 7 | Small images (under 20 KiB) are rejected, not retried | ✅ confirmed | tests (`…not_invoices_are_rejected_not_retried`) |
| 8 | Daily caps: 30 per organisation, 100 in total | ⚠️ tests only | `…caps_per_organisation_and_overall` |
| 9 | Forged or stale signatures and replayed tokens are refused | ✅ confirmed | tests; dev step 1 (403 `inbound.bad_signature`) and step 6 |
| 10 | Unknown addresses are dropped without a bounce (406) | ✅ confirmed | tests; dev step 1 (404 in the API, 406 to the sender) |
| 11 | Mailgun's spam flag drops the email without a retry | ⚠️ tests only | workflow test `…forged_and_spam…`. Real spam needs Mailgun (M10) |
| 12 | n8n has no editor in the cloud | ✅ confirmed | the dev smoke test (the root isn't 200; `/healthz` is 200) |
| 13 | n8n keeps no run history | ❌ was wrong, fixed | soft delete only (above). Since the fix: 0 runs and 0 files within a minute (test, and verified by hand) |
| 14 | The workflows are exported and versioned in git | ✅ confirmed | `automation/n8n/workflows/inbound-email.json`; the export round trip gave no diff |
| 15 | Secret values never pass through Terraform or git | ✅ confirmed | Terraform holds only secret URIs (`automation.tf`); the script writes through a deleted temp file; gitleaks passes |
| 16 | Both apps read the keys from Key Vault through managed identities | ✅ confirmed | dev step 1 (404, not 401: the keys match); the vault lists exactly 2 secrets |
| 17 | Logs never contain addresses, tokens, senders, subjects or file names | ✅ confirmed | test `…nothing_identifying_is_logged_or_audited`; dev step 7 |
| 18 | €0 at rest; one email wakes n8n for about 15 minutes, inside the free grant | ✅ with a caveat | the cooldown is configured, and the wake was measured (COSTS). The actual bill is read in Cost Management at the start of M6b |
| 19 | A cold start costs at most one retry, about 10 minutes, whatever Mailgun's timeout | ✅ confirmed on dev | both cut-off tests (above). Mailgun's real timeout is read from its logs in M10 |
| 20 | Mailgun: EU region in Belgium, forward only, delivery logs 1 day on the free plan, DPF by Mailgun's statement plus SCCs | caveat, stated | Mailgun's and Sinch's documents (ADR-0031); account-level points are legal open point 7, checked in M10 |
| 21 | Mailgun retries for 8 hours; 406 means no retry | caveat | Mailgun's documentation (ADR-0031); observed in M10 |
| 22 | The account export holds the inbox (without its address), and deletion removes it | ⚠️ tests only | `…export_holds_the_inbox_but_not_its_address`, `…deleting_the_account_removes_the_inbox` |
| 23 | Activity is kept 90 days and delivery tokens 2 days | ⚠️ tests only | `test_old_rows_are_purged`; the sweep runs on dev, but no row is old enough yet |
| 24 | n8n's licence allows this use | caveat, stated | the licence FAQ quotes in ADR-0030; not legal advice; ask license@n8n.io before charging (risk L4) |
| 25 | A forwarded real email appears processed | ⏳ open (M10) | needs the domain. The same path from the webhook on was checked on dev with simulated emails |
