# ADR-0031: Invoices by email: a secret forwarding address per organisation, through Mailgun (EU) and n8n

- **Status:** Accepted (2026-12-07). The mail service and the timing of the domain were decided by the owner.
- **Date:** 2026-12-07
- **Milestone:** M6a
- **Related:** [ADR-0030](0030-n8n-headless-workflows-from-git-key-vault.md) (n8n),
  [ADR-0013](0013-tenancy-org-scoped-routes.md) (tenancy)

## Context

- **Invoices arrive by email.** Today a user has to save each attachment and upload it.
- **PLAN.md M6 asks for:**
  - a per-organisation inbound address
  - idempotent ingestion (Message-ID)
  - attachment limits
- **Acceptance:**
  - A forwarded XRechnung appears processed.
  - Duplicate forwards create no duplicates.
  - The workflows are versioned in git.

## Facts checked (2026-12-07)

**Mailgun ([pricing](https://www.mailgun.com/pricing/)):**
- **The free plan:** "1 inbound route", "100 emails/day", "1 custom sending domain".
- **Hosting:** in the US or the EU, "your data can remain in the region of your choice".
- **The data processing agreement** comes from Sinch.

**How a route posts ([receive over HTTP](https://documentation.mailgun.com/docs/mailgun/user-manual/receive-forward-store/receive-http/)):**
- **Format:** `multipart/form-data`, with fields such as `recipient`, `message-headers` (a JSON string),
  `attachment-count` and `attachment-<n>`.
- **Responses:** "A HTTP 200 marks the webhook POST is successful", and "A HTTP 406 means the POST is rejected and it
  will not be retried".
- **Retries:** any other answer is retried for 8 hours, at 10, 15 and 30 minutes, then 1, 2 and 4 hours.
- **Timeout:** not published.
- **Size limit:** not published.

**Signatures ([securing webhooks](https://documentation.mailgun.com/docs/mailgun/user-manual/webhooks/securing-webhooks/)):**
- **What is signed:** "Hex-encoded HMAC-SHA256 of `timestamp + token`", keyed with the account-wide webhook signing
  key.
- **The signature does not cover the body.**
- **Mailgun's advice:** "cache the `token` value locally and do not honor any subsequent request with the same
  token", and check that the timestamp is "not too far from the current time".
- **Retries:** whether a retry is signed again is not stated.

**The legal limit:** § 7 (2) no. 2 UWG covers advertising email, not mail a user sends to themselves. Nothing is
sent to third parties.

## Options

1. **Connect the user's mailbox** (Gmail or Microsoft OAuth, read invoices automatically).
   - **No:**
     - n8n's licence forbids collecting users' credentials (ADR-0030).
     - It would give access to all of a person's mail.
     - Google and Microsoft review apps that ask for that kind of access.
2. **One shared mailbox at a free provider,** with plus-addressing.
   - **No:** a US host with no data processing agreement, for real invoices.
3. **Upload a saved email (`.eml`) on the website.**
   - **Pros:** possible with no domain, at €0.
   - **Cons:** still manual, and it saves little over uploading the attachment.
   - **Kept as an idea** for later.
4. **A secret forwarding address per organisation, at a mail service that posts to a webhook** (chosen).
   - **Why:** it is the only fully automatic option. A user can set "forward every mail from supplier X" once.
   - **Mail services considered:**
     - **Mailgun Free, EU:** chosen by the owner.
     - **Brevo:** inbound needs its own subdomain, and whether the free plan includes it is not verified.
     - **Postmark:** has an inbound address without a domain, but is US-hosted.
     - **Azure:** has no inbound email.

## Decision

**Option 4.**

### Addresses
- **The format:** `<token>@<mail-domain>`. The token is 128 random bits, base32 in lower case (26 characters).
- **Off by default.** An owner turns it on in Settings → "Email inbox".
- **What the database keeps:** only `sha256(token)`, in `inbound_addresses`. The address is shown once, when it is
  created or rotated, and can't be looked up later.
  - **Why:** a database leak then doesn't reveal working addresses.
  - **Losing the address** means rotating to a new one.
- **Rotation** makes a new token, and the old one stops working at once. The inbox can also be turned off.

### The path
```
mail → Mailgun EU (MX for <mail-domain>, one route: match_recipient(".*@<mail-domain>") → forward(n8n))
     → n8n workflow inbound-email
         drop if Mailgun's spam flag is set (406)
         Message-Id from message-headers; at most 10 attachments
         for each attachment: POST {api}/automation/inbound/documents (multipart: the file, plus timestamp,
         token, signature, recipient, message_id; Authorization: Bearer <automation key>)
         an email without attachments → one call without a file, so it still shows in the activity
     → the answer to Mailgun:
         all OK → 200
         any 5xx → 500 (Mailgun retries)
         otherwise → 406 (a forged signature, an unknown address, a cap reached: no retry, no bounce)
```

### The API checks everything, because it holds the state
The route is `POST /automation/inbound/documents`, in this order:
1. **The automation key** (bearer, compared in constant time) → otherwise 401. The key works only on
   `/automation/*`.
2. **The Mailgun signature:**
   - **The check:** HMAC-SHA256(signing key, timestamp + token), compared in constant time → otherwise 403
     `inbound.bad_signature`.
   - **The timestamp** must be between 24 hours ago and 5 minutes ahead, which covers the 8-hour retry window.
3. **Replay protection.**
   - **The problem:** the signature doesn't cover the body. Whoever captures one signed post could reuse its
     signature with other attachments, or for another address.
   - **The rule:** each Mailgun token is bound to the first `(address, Message-Id)` it was seen with, in
     `inbound_deliveries` (`token_hash` primary key, purged after 2 days).
   - **The outcome:**
     - The same token with the same email is fine: several attachments, or a retry with the original signature.
     - The same token with something else → 403 `inbound.replay`.
     - A retry signed afresh simply brings a new token.
4. **The address:**
   - The recipient's domain must equal `INBOUND_MAIL_DOMAIN`.
   - `sha256(local part)` must match an enabled address → otherwise 404 `inbound.unknown_address`.
5. **Caps,** counting new documents by email over the last 24 hours:
   - **30 per organisation, 100 overall** → 429 `inbound.limit_reached`.
   - **Why:** a leaked address can't run up the AI costs.
6. **The file:** through the same `intake.add_document` as an upload.
   - **The checks:** type sniffing (PDF, XML, PNG, JPEG), 20 MiB, empty files rejected.
   - **Dedupe:** by `(org_id, sha256)`, so the same attachment never becomes two documents, however often it is
     forwarded.
   - **Labels:** `source="email"`, `uploaded_by=NULL`.
   - **Audit:** `document.received_by_email`, with IDs only.
7. **The activity record:** `inbound_emails`, one row per `(org, sha256(Message-Id))`.
   - **What it holds:** the time and the counts of new, duplicate and rejected attachments.
   - **Never stored:** the sender, the subject, the body or any header.
   - **No Message-Id?** Then the Mailgun token stands in for it.

### The domain, and who does what (owner decisions, 2026-12-07)
- **The mail service:** Mailgun Free, EU region. The owner creates the account.
- **The domain is decided at the end of M6a.**
  - **The cost:** €4.71 the first year at INWX, then €3.60 a year. `belegfluss.de`, `.eu` and `.app` are taken.
  - **Until then:** everything is built and tested with simulated emails, meaning posts signed exactly like Mailgun's
    (`scripts/automation/send-test-email.py`).
  - **Without a domain:** `INBOUND_MAIL_DOMAIN` stays empty, the feature shows as "not available yet", and the
    acceptance check "a real forward" stays open.

### Sub-processor
- **Mailgun (Sinch) processes an email only if an organisation turned on its inbox and the email was sent to that
  address.**
- **The terms (AVV §6) list it conditionally**, so `TERMS_VERSION` changes.
- **The privacy policy** says what passes through Mailgun and what Belegfluss keeps.

## Consequences

- **The address works like a password.**
  - **Mitigations:**
    - 128-bit tokens
    - hashed storage
    - rotation
    - caps
    - attachments only (bodies are ignored)
    - type sniffing
    - Mailgun's spam flag
  - **No sender allowlist:** Belegfluss stores no email addresses (data minimisation, ADR-0027). It could be added
    as an opt-in later.
- **Invoices sent as links** instead of attachments aren't fetched. That is a stated limit.
- **Unknown addresses are dropped silently** (406, no bounce). A sender gets no error message, but no backscatter
  spam is created either.
- **Without a published Mailgun timeout,** a cold start may cost one retry, a delay of about 10 minutes (ADR-0030).
  Measured on dev on 2026-12-07 (ADR-0030, update): the retry is stored whatever the timeout.
- **The free plan has one route,** so it belongs to prod. Dev is tested with simulated emails only.
