# ADR-0032: Email out: the API sends with Azure Communication Services, keyless; double opt-in; links, not attachments

- **Status:** Accepted (2026-12-07). Who sends, and how often the accountant gets a link, were decided by the owner.
- **Date:** 2026-12-07
- **Milestone:** M6b
- **Related:** [ADR-0031](0031-inbound-email-forwarding-address.md) (email in),
  [ADR-0009](0009-accountant-export-zip-and-csv-first.md) (the export),
  [ADR-0021](0021-keyless-runtime-shared-free-tier-database.md) (keyless)

## Context

- **PLAN.md M6 asks for:**
  - notifications ("3 invoices need your check"), opt-in, with the address confirmed by double opt-in
  - a scheduled export to the accountant, as an expiring download link
  - DATEV only if accountants ask for it
- **What exists:**
  - the export ZIP (originals plus `summary.csv`, ADR-0009) as a download in Settings
  - a sweep job every 15 minutes (`sweep.py`)
  - the apps sign in to Azure as a managed identity
- **The app stores no email addresses** (ADR-0027), and its tokens carry only `tid` and `oid`.
- **The mail domain is bound only in M10** (owner, 2026-12-07).

## Facts checked (2026-12-07)

**Azure Communication Services (ACS) Email:**

| | Per minute | Per hour | Can it be raised? |
|---|---|---|---|
| **Azure-managed domain** | 5 | 10 | "No" |
| **Custom domain** (default) | 30 | 100 | "Yes", on request (up to 72 h) |

- **Both limits are per subscription** ([service limits](https://learn.microsoft.com/azure/communication-services/concepts/service-limits)).
- **The managed sender** looks like `donotreply@<guid>.azurecomm.net`. Microsoft: "You can start with development
  by using the Azure Managed domain and switch to a custom domain when you're ready"
  ([domains](https://learn.microsoft.com/azure/communication-services/concepts/email/email-domain-and-sender-authentication)).
- **A custom domain** needs a TXT record for ownership, then SPF and DKIM records.
- **Data location:** "The system processes email message content in real-time, using the resource's Data
  Location" ([privacy](https://learn.microsoft.com/azure/communication-services/concepts/privacy)).
- **Price:** €0.0002 per email and €0.0001 per MB, with no fixed fee
  ([Azure Retail Prices API](https://prices.azure.com/api/retail/prices), service "Email", read 2026-12-07).

**Signing in without a key:**
- Email accepts "Access Key or Microsoft Entra authentication"
  ([authentication](https://learn.microsoft.com/azure/communication-services/concepts/authentication)).
- **The only built-in role** is "Communication and Email Service Owner" (`az role definition list`). It includes
  `ListKeys`, `RegenerateKey` and `delete`.
- **Microsoft documents three permissions for sending with Entra ID:** `CommunicationServices/Read`,
  `CommunicationServices/Write` and `EmailServices/write`. They are documented for SMTP
  ([SMTP authentication](https://learn.microsoft.com/azure/communication-services/quickstarts/email/send-email-smtp/smtp-authentication)),
  not for the SDK. The dev check confirms them for the SDK.

**The Python SDK:**
- `azure-communication-email`, `EmailClient(endpoint, credential)`, which accepts a `TokenCredential`.

## Options

| Option | For | Against |
|---|---|---|
| **A. The API sends with ACS, keyless (chosen)** | the API already knows what is due; no key exists; works on dev today with the managed domain; Microsoft is already the processor | the managed sender is unbranded and limited until M10 |
| B. n8n sends (a second workflow) | a second n8n workflow on the CV | one more hop, n8n's 90 s cold start, and n8n would need its own way to sign in to the mail service. More moving parts for the same result. Not chosen by the owner |
| C. Mailgun sends | the same provider as email in | needs the domain (M10), and a key in Key Vault |
| Attachments instead of a link | nothing to click | invoices would sit in mailboxes and pass through the mail provider; size limits |
| The token in the URL path or query | simple | URLs end up in request logs (App Insights stores request URLs) |

## Decision

1. **The API and the sweep job send with ACS,** signed in as the app identity with a custom role "Belegfluss email
   sender", holding only the three documented permissions.
   - **Resources per environment:** an Email Communication Service with an Azure-managed domain (no engagement
     tracking), plus a Communication Service, both in data location Europe.
   - **`EMAIL_OUT_ENABLED`** switches the apps' settings. Dev is on now; prod stays off until the domain is bound in
     M10.
2. **Double opt-in for every address:**
   - The member enters an address for their own daily note, or for the organisation's accountant.
   - The API sends a confirmation link, valid 7 days, and nothing else until it is confirmed.
   - **Caps:** 3 confirmation emails per organisation and 20 in total per day.
   - **Addresses never confirmed** are deleted after 30 days.
3. **The daily note:**
   - From 07:00 Europe/Berlin, at most once a day.
   - Only for documents that newly need a check (`needs_review` or `failed` since the last note).
   - Counts and a link only.
4. **The monthly link:**
   - From the 1st, for the previous month, if it has approved documents. One per organisation and month.
   - **Valid 14 days.** Turning the accountant off, or the accountant's stop link, ends it at once.
   - **The ZIP is built at download time** with the same code as the Settings export (`export.collect`).
   - **A failed send** is retried with a new token, at most 3 times.
5. **Tokens never reach a server URL.**
   - **The links:** `https://<web>/email/confirm#<token>`, `…/email/stop#<token>` and `…/download#<token>`.
   - **The pages** read the fragment, remove it from the address bar, and POST it to `/public/…` in the body.
   - **The answer:** unknown, used, expired and revoked tokens all get the same 404.
   - **Storage:** confirmation and download tokens only as SHA-256. The stop token is stored as is: every email must
     carry it, and it can only stop emails. *(Corrected 2026-12-07: every note and every monthly link carries it.
     Confirmation emails have none, because nothing else is sent until the address is confirmed.)*

## Consequences

- **About €0.** ACS has no fixed fee, and the sweep job already runs.
- **The Communication Service still has access keys,** and the azurerm provider keeps them in the Terraform state.
  Belegfluss never reads them, and the state lives in the locked-down state account (ADR-0020). The provider has no
  setting to switch local authentication off.
- **Until M10, the managed domain allows 10 emails an hour per subscription,** shared by dev and prod. Emails may
  land in spam. That is enough for the dev check; prod sends only once the custom domain is bound.
- **Whoever holds a monthly link can download that month's approved documents for 14 days.** The link is a 128-bit
  token, revocable, audited per download, and never in a server URL.
- **The terms are unchanged:** the AVV already authorises Microsoft Azure.
- **The privacy policy gained "Emails from Belegfluss":**
  - the purposes, double opt-in, and the stop link
  - the legal bases: Art. 6 (1) (b) for the member's own notes; (f) for the accountant's address, on the user's
    instruction
  - how long things are kept
- **Not built:** DATEV export, a quarterly option, escalating reminders.

## Update (2026-12-07): what the dev check showed

Details in [M6b.md](../milestones/M6b.md).
- **The three permissions are enough for the SDK too.** The app identity sends with only the custom role.
- **Every email landed in Gmail's spam folder,** as expected for the managed domain. This is why prod waits for the
  custom domain.
- **A stop link ends only its own kind of email.** The note's link ends the notes; the accountant's link ends the
  monthly links and the open one. One address can be both, so the stop page now says "these emails", not "this
  address" (#41).
- **The ZIP from a link has the same files and contents as the Settings export,** but not the same bytes: each ZIP
  stores the time it was built.
- **"From the 1st" means the first sweep on or after the 1st,** so an accountant confirmed mid-month gets last
  month's link at once.
