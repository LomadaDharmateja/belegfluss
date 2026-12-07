# Runbook: emails from Belegfluss (M6b)

Daily notes for members and the accountant's monthly link. Decision:
[ADR-0032](../decisions/0032-email-out-azure-communication-services.md).

```
Settings (address) → API → confirmation link (double opt-in) → the person confirms on /email/confirm#<token>
sweep job (every 15 min) → notify.run_due → ACS (Managed Identity, custom role) → note / monthly link
accountant → /download#<token> → POST /public/exports/download → ZIP (built like the Settings export)
```

## 1. Switch it on for an environment

1. **Prerequisites, applied by the owner before the first deploy with this code** (ADR-0020). Plan each to a file
   and apply that file.
   - **The bootstrap stack:** registers `Microsoft.Communication` (about 3 minutes).
   - **The shared stack:** the custom role "Belegfluss email sender", and its place in the pipeline's allowlist.
2. **Deploy.** Terraform creates, in data location Europe:
   - the Email Communication Service, with its Azure-managed domain
   - the Communication Service
   - the role assignment for the app identity

   Nothing is sent yet.
3. **Switch it on:** `gh variable set EMAIL_OUT_ENABLED --env <env> --body true`, then run the release.
   - The `api` and the `sweep` job get `BELEGFLUSS_EMAIL_SENDER_KIND=acs`, the endpoint and the sender address.
   - Settings shows "Emails from Belegfluss".
4. **Prod waits for the custom domain (§3).** The managed domain's sender is unbranded, and it allows only 10 emails
   an hour per subscription, shared with dev.

## 2. Check it (dev)

1. **Settings → Emails from Belegfluss → Notes for you:** enter your address.
   - The confirmation comes from `DoNotReply@<guid>.azurecomm.net`. Look in spam too.
   - Click the link: Settings shows "On: …".
2. **The daily note:**
   - It needs a document that newly needs a check, for example an official test invoice with errors.
   - The next sweep at or after 07:00 Berlin sends the note. Run the sweep at once with
     `az containerapp job start -n sweep -g rg-belegfluss-<env>`.
   - It comes once a day.
3. **The accountant:** enter a second address of yours, and confirm it.
   - Approve a document dated in the previous month.
   - The next sweep sends last month's link. **The rule:** the first sweep from 07:00 on or after the 1st sends it, if
     none was sent for that month yet. So an accountant confirmed mid-month gets last month's link at once.
   - The download page shows the month and the count; the ZIP matches the Settings export for that month.
   - "Turn off" ends the link at once (404).
4. **Stop link:** the link at the bottom of a note ends the notes; the one in a monthly link email ends the
   accountant's links, and the open link with them. Each ends only its own kind, even when both use one address.
   Confirmation emails have no stop link: nothing else is sent until the address is confirmed.
5. **Done once on dev (2026-12-07):** [M6b.md](../milestones/M6b.md), "The dev check".

## 3. The custom domain (M10, with the domain for email in)

1. **Azure portal → Email Communication Service → Provision domains → Add a custom domain.** For example
   `mail.<domain>`, kept separate from Mailgun's `in.<domain>`.
2. **Add the records the portal shows** at the registrar:
   - a TXT record (ownership)
   - SPF (TXT)
   - DKIM and DKIM2 (CNAME)

   Then verify. DNS changes take effect in 15–30 minutes.
3. **Connect the verified domain** to the Communication Service, and set the sender address.
   - **Terraform today knows only the managed domain.** Add the custom domain as an
     `azurerm_email_communication_service_domain` with `domain_management = "CustomerManaged"`, then switch the
     association and `BELEGFLUSS_EMAIL_SENDER_ADDRESS` to it, in a PR.
4. **Prod:** `gh variable set EMAIL_OUT_ENABLED --env prod --body true`, then release, then check (§2) with your own
   addresses.
5. **More than 100 an hour** needs a quota request (up to 72 h). Not expected for the pilot.

## 4. Running it

- **Nothing arrives:**
  1. **App Insights → traces of `belegfluss.notify`:** "not sent: <error type>" means ACS refused.
     - **`ClientAuthenticationError` or 403:** the role assignment is missing, or still propagating.
     - **Rate limit:** the managed domain's 10 an hour.
  2. **Is the address confirmed?** Settings shows "Waiting for confirmation" until it is.
  3. **Look in spam.** With the managed domain, every email of the dev check landed in Gmail's spam folder
     (2026-12-07).
  4. **Did the sweep run?** `az containerapp job execution list -n sweep -g rg-belegfluss-<env> -o table`. The note
     goes out only from 07:00 Berlin, once a day, and only for documents that newly need a check since the last
     note (or since the address was confirmed).
- **A monthly link failed:** it is retried by the next sweeps with a new token, at most 3 times. Settings shows "Not
  sent yet". After 3 failures, turning the accountant off and on again starts over the next month.
- **Logs never contain** addresses, tokens or business names. Search by substring to check (see
  [inbound email](inbound-email.md) §4).
- **Abuse:** confirmation emails are capped at 3 per organisation and 20 in total per day. The API answers
  `email.limit_reached`.
