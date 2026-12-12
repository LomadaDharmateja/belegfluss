# ADR-0040: The product is renamed Invoklar before the public launch; the code keeps "belegfluss"

- **Status:** Accepted (2026-12-12). Decided by the owner in the M10 plan.
- **Date:** 2026-12-12
- **Milestone:** M10a
- **Related:**
  - [ADR-0029](0029-build-before-recruiting-pilot-paused.md): it opened risk L7 ("check the name before the public
    posts, rename if needed"). This ADR closes it.
  - [ADR-0030](0030-email-ingestion-mailgun-n8n.md) and [ADR-0032](0032-emails-out-azure-communication-services.md):
    their mail domain is now `invoklar.de`.

## Context

Risk L7 said the name had to be checked before anyone is invited publicly. The check on 2026-12-12 found:

1. **Another company uses the name in our market.**
   - **The product:** belegfluss.com presents "Belegfluss, ein Produkt der Cheveo GmbH" (© 2026), in early access.
   - **What it does:** finds missing receipts for tax firms, asks their clients for them, and makes the month ready
     for export.
   - That's bookkeeping documents for German businesses, the same field as ours.
2. **Their name holds every obvious domain.** `belegfluss.de`, `.eu`, `.app`, `.com` and `.cloud` all have
   nameservers (DNS lookups, 2026-12-12). `.com` serves the product page; the others don't answer.
3. **No trademark is registered.**
   - **The query:** DPMAregister, German, EU and international marks, for "Belegfluss", for `?beleg?fluss?`, and for
     the applicant "Cheveo".
   - **The result:** no hits.
4. **No registered trademark doesn't make the name free.** In Germany a name used in business can be protected
   without registration (Markengesetz §5: company names and titles of works, including software). Launching
   publicly under the same name, in the same field, invites a warning letter (Abmahnung) and confuses both sides'
   users.

This is not legal advice. A lawyer would give a firmer answer, at a cost this project doesn't have.

## Options

1. **Rename before the launch.** About half a day of work and a new domain (about €5 in the first year). The
   conflict is gone before anyone outside sees the product.
2. **Keep the name and accept the risk.** No work, but the risk grows with every post, and a search for the name
   shows the other product.
3. **Keep the name and stay a portfolio project,** with no public product and no pilot recruiting. That gives up
   M10's launch and the pilot (ADR-0029).

## Decision

**Option 1, and the new name is Invoklar** ("invoice" + "klar", the German word for clear). It reads the same for
English and German speakers, like the bilingual app.

**Checked on 2026-12-12:**
- **Domains:** `invoklar.de`, `.com` and `.eu` have no DNS records (NXDOMAIN).
- **The register:**
  - DPMAregister (expert search, German, EU and international marks) has no mark "invoklar". The same query also
    covered the other candidates: "eingangsklar", "eingangslotse", "klarleser" and "xklar".
  - **The control:** `marke="lexoffice" oder marke="invoklar"` returned 3 lexoffice marks, so the query works.
- **The web:** a search for "Invoklar" found no product or company.
- **Caveat:** these are exact-name checks. Only a paid professional search also finds marks that merely sound
  similar.

**What changes is what users and readers see:**
- the app's name and every text that names the service, in German and English
- the legal pages (so their versions change, and existing accounts accept them once more)
- the emails, and the README in the data export
- README, ARCHITECTURE and the launch material

**What keeps "belegfluss", on purpose:**
- **Internal names:** the Python and npm packages, the `BELEGFLUSS_*` settings, the finding codes `BF-*`, the Azure
  resource names, the custom role, and the telemetry service names. Renaming them would touch every deploy for no
  user-visible gain.
- **The GitHub repository name.** GitHub's OIDC tokens name the repository (`repo:…/belegfluss:environment:…`), and
  Azure's federated credentials trust exactly that subject. A rename would break every deploy until each credential
  is changed.
- **The milestone docs, ADRs and the log.** History isn't rewritten: they describe what was built under the old
  name. The README says "formerly Belegfluss".
- **The Hugging Face model and the M7 notebook,** which are published under their old names.
- **The sign-in address** `…ciamlogin.com` keeps the tenant's subdomain. A custom sign-in domain needs Azure Front
  Door, which costs every month. The tenant's and the app's display names change to Invoklar.

## Consequences

- **Risk L7 is closed for the exact name.** If a similar mark appears later, the plan is the same: check, then
  rename early.
- **The mail domain becomes `invoklar.de`:** `in.` for invoices by email (Mailgun), `mail.` for emails from the app
  (Azure Communication Services), and `app.` for the web (M10b).
- **Readers of the repo see two names.** The README and ARCHITECTURE explain the codename, and so does this ADR.
- **A test keeps the old name out of every user-visible message,** so it can't creep back in.
