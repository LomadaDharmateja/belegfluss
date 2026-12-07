# Legal texts (M5b)

The texts users see live in the web app, so they ship with the code and carry one version date:
- **Impressum:** `apps/web/src/app/impressum/page.tsx`. Name, address and email are filled in at runtime (ADR-0027),
  never in git.
- **Privacy policy:** `apps/web/src/legal/PrivacyDe.tsx` (binding) and `PrivacyEn.tsx` (translation).
- **Terms of use with the data processing agreement (AVV) and the technical and organisational measures (TOMs):**
  `apps/web/src/legal/TermsDe.tsx` (binding) and `TermsEn.tsx`.
- **Version:** `apps/web/src/legal/version.ts` must equal `TERMS_VERSION` in `apps/api/src/belegfluss/legal.py`. A
  test checks it. A new date asks every user to accept again.

The [records of processing](processing-records.md) (Art. 30 GDPR) are an internal document; they are here because the
repository is the project's documentation.

## Status: careful drafts, not legal advice

They were written by the engineer (with Claude) from the legal checklists:
- [§ 5 DDG](https://www.gesetze-im-internet.de/ddg/__5.html) for the Impressum
- [Art. 13 GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj) for the privacy policy
- Art. 28 (3) GDPR for the AVV, and Art. 32 for the TOMs
- [§ 25 TDDDG](https://www.gesetze-im-internet.de/ttdsg/__25.html) for storage in the browser

They name exactly what the system does (ARCHITECTURE §7, ADR-0021, ADR-0025, ADR-0027).

The owner is responsible for them and reviews every version before it goes live. A professional check is recommended
before the pilot grows beyond a few users.

**Style:** the app's German speaks to users with "du"; the legal texts use the formal "Sie", as binding texts
usually do.

## Points to check (open)

| # | Point | Why it matters | Status |
|---|---|---|---|
| 1 | The research consent covers the user's own data. For **third parties' data** in their invoices, the privacy policy relies on a legitimate interest (Art. 6 (1) (f)), limited to consenting accounts | Using pilot invoices to train a model (M7) makes Belegfluss a controller for that use | open, before any training on pilot data |
| 2 | Microsoft's contracting entity for EEA customers and its transfer safeguards. The texts say "Microsoft" and "appropriate safeguards (Art. 46 GDPR) under the Data Protection Addendum", without naming the entity or the EU-U.S. Data Privacy Framework | Neither could be confirmed from Microsoft's own pages on 2026-12-03 | open |
| 3 | The Azure OpenAI abuse-monitoring storage period | Microsoft's page names the place (the resource's geography, human review in the EEA) but no period. The texts name none either | stated as on Microsoft's page |
| 4 | § 5 DDG applies to "geschäftsmäßige, in der Regel gegen Entgelt angebotene" services; a free pilot may be outside it | The owner chose to publish an Impressum anyway: it is expected by users and costs nothing | decided (owner, 2026-12-03) |
| 5 | Liability limited to intent and gross negligence for a free service | Standard for free services (by analogy to §§ 521, 599 BGB); for businesses only | professional check |
| 6 | The IP masking claim ("IP addresses are masked when stored") | Application Insights masks client IPs by default | ✅ verified 2026-12-04: `ClientIP = 0.0.0.0` in every request row over 7 days, 896 on dev and 127 on prod ([M5b](../milestones/M5b.md#the-dev-walkthrough-2026-12-04)) |
| 7 | Mailgun (M6a): the contracting Sinch entity isn't named in the current DPA; DPF certification is Mailgun's own statement (not checked on dataprivacyframework.gov); whether a `forward()`-only route keeps the message isn't stated | The texts say only what was confirmed: Sinch group, EU region in Belgium, no `store()` used, delivery logs 1 day on the free plan, DPF by Mailgun's statement plus SCCs in the DPA | open: check in the Mailgun account when it is created (moved to M10, when the domain is bound) |
| 8 | n8n (M6a) handles the whole email while passing the attachments on. The privacy policy says the sender, subject and text are not stored | Since the fix on 2026-12-07, n8n erases each run and its attachment files within about a minute (tested). Fragments of the header fields stay in unused pages of n8n's database inside the container until it stops: at most about 15 minutes after the last email on Azure, reachable only by the owner (ADR-0030, update) | accepted as transient processing; professional check whether the privacy policy should say so |

## Facts the texts rely on (checked 2026-12-03)

| Fact | Source |
|---|---|
| Impressum items: name, address, email | [§ 5 DDG](https://www.gesetze-im-internet.de/ddg/__5.html) |
| No consent for storage strictly necessary for a service the user explicitly wants | [§ 25 (2) no. 2 TDDDG](https://www.gesetze-im-internet.de/ttdsg/__25.html) |
| Azure OpenAI: prompts and completions aren't used to train models; Data Zone EU processes in EU member states; abuse-monitoring data is stored in the resource's geography, and human review for EEA resources happens in the EEA | [Microsoft Learn: data privacy](https://learn.microsoft.com/en-us/azure/ai-foundry/responsible-ai/openai/data-privacy) |
| Entra External ID keeps logs 7 days (Basic plan) | [Microsoft Learn: data retention](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/reference-reports-data-retention) |
| PostgreSQL backups 7 days, blob soft delete 7 days, Log Analytics and Application Insights 30 days | `infra/shared/main.tf`, `infra/environment/main.tf`, `infra/environment/monitoring.tf` |
| Invoices are kept 8 years | § 14b UStG, § 147 AO ([research F18](../research/einvoicing.md)) |
| Mailgun: a brand of Sinch AB (publ); EU-region data in Google Cloud `europe-west1` (Belgium); free plan "1 day of log retention"; the DPA (version 8, 29 Oct 2025) names the EU SCCs and, "for Sinch Email", the EU-US DPF; Mailgun Technologies, Inc. states DPF certification (checked 2026-12-07) | [Mailgun privacy policy](https://www.mailgun.com/legal/privacy-policy/), [Sinch DPA](https://sinch.com/legal/terms-and-conditions/other-sinch-terms-conditions/data-protection-agreement/), [Sinch sub-processors](https://sinch.com/legal/data-protection-agreement-sub-processors/), [Mailgun pricing](https://www.mailgun.com/pricing/) |
