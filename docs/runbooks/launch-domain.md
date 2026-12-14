# Runbook: the domain `invoklar.de` on prod (M10b)

**What it gives:**
- `app.invoklar.de` for the web
- `mail.invoklar.de` as the sender of Invoklar's emails
- `in.invoklar.de` for invoices by email

The default addresses keep working throughout.

**About 45 minutes in total**, most of it waiting for DNS. 👤 = the owner (registrar, Mailgun, sign-ins, approvals).
Commands run from the repository root in PowerShell, after `az login`. Placeholders:
- `<sfx>`: the resource name suffix (GitHub secret `NAME_SUFFIX`)
- `<tenant-id>`: the External ID tenant
- `<prod web>`: the current prod web address

**Why these pieces:**
- **DNS records** are entries at the registrar that point a name somewhere:
  - a CNAME says "this name is that other name"
  - a TXT holds a proof for Azure or Mailgun
  - MX records say where email for a name is delivered
- **Separate subdomains:** each service gets its own, so their records never collide (ADR-0040).

## 1. Buy the domain 👤
1. Buy `invoklar.de` at INWX: €5.97 in the first year (€5.02 plus 19 % VAT), then €4.65 a year (INWX, 2026-12-14).
   - **Payment:** INWX pays from an account balance. Top it up under Payment with PayPal or card first; a bank
     transfer takes 2–3 working days ([INWX help](https://kb.inwx.com/en-us/4-billing/81-when-will-my-payment-be-added-to-the-customer-account)).
   - **Skip:** the trustee service and the SSL add-on (Azure issues the certificate for free).
2. Keep INWX's own nameservers. Every record below goes into INWX → Domains → `invoklar.de` → DNS.
3. **Optional:** forward the bare `invoklar.de` to `https://app.invoklar.de` in INWX's web forwarding.

## 2. Release once with `MAIL_DOMAIN` (creates the email domain in Azure)
```powershell
gh variable set MAIL_DOMAIN --env prod --body mail.invoklar.de
gh workflow run deploy --ref main
```
👤 Approve the prod stage in GitHub → Actions. Terraform creates the domain and its sender `noreply`, displayed as
"Invoklar". Nothing sends from it yet.

## 3. All DNS records at once 👤

**1. The web** (prints the two records):
```powershell
scripts/azure/web-domain.ps1 -Environment prod -Domain app.invoklar.de
```
Add them:

| Type | Host | Value |
|---|---|---|
| CNAME | `app` | `<prod web host>` |
| TXT | `asuid.app` | `<verification ID>` |

**2. Email out** (prints four records: the ownership TXT, SPF, DKIM and DKIM2):
```powershell
scripts/azure/mail-domain.ps1 -Environment prod -NameSuffix <sfx> -Domain mail.invoklar.de
```
Add all four exactly as shown. The SPF record goes on `mail`, not on the bare domain.

**3. Invoices by email (Mailgun):**
1. Create a Mailgun account on the **Free** plan.
   - **Untick "Add a credit card to remove the limit!"** on the signup form. Ticked (the default on 2026-12-14),
     it starts a 30-day trial of a paid plan ($35 a month afterwards). Unticked, the form says free accounts
     without a card are limited to 100 messages a day.
   - Choose the **EU** region when adding the domain. Mailgun's pricing page (checked 2026-12-12)
   lists it with 1 inbound route, 100 emails a day, 1 custom domain and 1 day of log retention.
2. Add the domain `in.invoklar.de`.
3. Add the records Mailgun shows: two MX records for `in`, plus its TXT records.

**4. Wait** 15–30 minutes.

## 4. Bind the web address and the sign-in

**1. The certificate** (checks the records, then Azure issues and binds a free certificate):
```powershell
scripts/azure/web-domain.ps1 -Environment prod -Domain app.invoklar.de -Bind
```

**2. 👤 The sign-in redirect.** The script **replaces** the list, so name both addresses:
```powershell
az login --tenant <tenant-id> --allow-no-subscriptions
scripts/azure/entra-signin.ps1 -TenantId <tenant-id> -RedirectUris https://<prod web>,https://app.invoklar.de
```

**3. 👤 The tenant's name:** in the Entra admin center of the External ID tenant, Overview → Properties → Name:
Invoklar. Microsoft's sign-in page shows this name ("Sign in to access …"); Graph showed no custom branding.
- **Keep the app registrations' names** (`belegfluss-web`, `belegfluss-api`). Users don't see them, and
  `entra-signin.ps1` finds them by name, so renaming them would make it create duplicates.
- The sign-in address `…ciamlogin.com` keeps its subdomain (ADR-0040).

## 5. Verify the email domain
```powershell
scripts/azure/mail-domain.ps1 -Environment prod -NameSuffix <sfx> -Domain mail.invoklar.de -Verify
```
It waits until Domain, SPF, DKIM and DKIM2 are `Verified`.

## 6. Invoices by email: the keys 👤
```powershell
scripts/azure/automation-secrets.ps1 -Environment prod -NameSuffix <sfx> -SetMailgunKey
```
Paste Mailgun's "HTTP webhook signing key" (Mailgun → Settings → API Security) at the hidden prompt. Nobody else
sees it.

## 7. Switch everything on in one release
```powershell
gh variable set WEB_DOMAIN --env prod --body app.invoklar.de
gh variable set MAIL_DOMAIN_VERIFIED --env prod --body true
gh variable set EMAIL_OUT_ENABLED --env prod --body true
gh variable set INBOUND_MAIL_DOMAIN --env prod --body in.invoklar.de
gh variable set AUTOMATION_ENABLED --env prod --body true
gh workflow run deploy --ref main
```
👤 Approve prod. The smoke test then runs against `https://app.invoklar.de`.

## 8. The Mailgun route 👤
n8n exists now, so its address is known: `az containerapp show -n automation -g rg-belegfluss-prod --query
properties.configuration.ingress.fqdn -o tsv`.

Mailgun → Send → Receiving → **Routes** tab → the arrow next to "Create forwarding rule" → **Create route**. Expression
type **Custom**:
- **Expression:** `match_recipient(".*@in.invoklar.de")`
- **Actions:** `forward("https://<automation host>/webhook/inbound-email")` and `stop()`
- **No `store()`** (privacy policy, section 9)

## 9. Checks, with the owner's addresses only
1. **Sign-in:** sign in on `https://app.invoklar.de`; accept the updated terms once.
2. **Invoices by email:**
   1. Settings → Email inbox → Turn on.
   2. From your own mailbox, forward an email with the sample XRechnung attached. It appears processed.
   3. A second forward creates no duplicate.
3. **Emails out:**
   1. Settings → Emails from Invoklar → your address. The confirmation arrives from "Invoklar"
      `<noreply@mail.invoklar.de>`.
   2. Note whether it lands in spam (M6b's managed domain always did).
4. **Mailgun's logs:** read the delivery's duration and size there (M6a's open point about its timeout and size
   limit).

## 10. DMARC, report-only (after the checks) 👤
**Done on 2026-12-15:** INWX's nameserver, 1.1.1.1 and 8.8.8.8 return the value below.

One TXT record in the `invoklar.de` zone:

| Type | Host | Value |
|---|---|---|
| TXT | `_dmarc` | `v=DMARC1; p=none` |

**Why:**
- **It publishes a DMARC policy for the domain.** `p=none` asks receivers to take no specific action, so nothing
  is blocked or sent to spam because of it ([RFC 7489 §6.3](https://www.rfc-editor.org/rfc/rfc7489#section-6.3),
  now obsoleted by RFC 9989).
- **One record covers `mail`.** A receiver that finds no record at `_dmarc.mail.invoklar.de` looks up the
  organisational domain `invoklar.de` (RFC 7489 §6.6.3). Our emails are DKIM-signed for `mail.invoklar.de` and sent
  from `noreply@mail.invoklar.de`, so they can pass DMARC.
- **Google requires DMARC only from senders of 5,000 or more messages a day,** and accepts `p=none`
  ([Google's sender guidelines](https://support.google.com/a/answer/81126)). For everyone else it's a good signal,
  not a requirement.
- **No `rua` (reports):** they would need a mailbox on the domain, or an authorisation record at another one.

**Check:** `nslookup -type=TXT _dmarc.invoklar.de 1.1.1.1` shows the value. The next email from Invoklar shows
`DMARC: PASS` in Gmail's "Show original".

## Undo
- **Turning things off:** `gh variable set <NAME> --env prod --body false` (or `""` for the domains), then release.
- **What stays:** the managed certificate and the hostname stay bound until removed with
  `az containerapp hostname delete`.
