# Records of processing activities (Art. 30 GDPR)

Internal record for Belegfluss, kept with the code. As of 2026-12-07 (M6a). The controller and processor is the
person named in the Impressum (not repeated here: no personal details in git). No data protection officer is
appointed.

## A. As controller (Art. 30 (1))

| Activity | Purpose | Legal basis | Data subjects | Data | Recipients | Retention | Measures |
|---|---|---|---|---|---|---|---|
| A1 Website and API operation | deliver the service, keep it secure and running | Art. 6 (1) (f) | visitors, users | technical request data; telemetry with request paths, results, durations, random organisation and document IDs; IPs masked | Microsoft (Azure) | telemetry and logs 30 days | TOMs (terms annex); no content or file names in logs (tested) |
| A2 Sign-in | identify users | Art. 6 (1) (b) | users | email address, display name, sign-in logs | Microsoft (Entra External ID) | until 30 days after account deletion; logs 7 days | email one-time code, no passwords |
| A3 User account | provide the account, prove acceptance and consent | Art. 6 (1) (b); (c) with Art. 7 (1); (f) | users | IDs, sign-up date, terms version and time, research consent version and time, audit log of actions (IDs only) | Microsoft (Azure) | until account deletion; backups 7 days | as A1 |
| A4 The user's own data in their documents | provide the service | Art. 6 (1) (b) | users (e.g. sole traders) | as in B1 | Microsoft (Azure, Azure OpenAI) | until account deletion | as B1 |
| A5 Research use (optional) | measure and improve reading accuracy | Art. 6 (1) (a) for the user's data; (f) for third parties' data in those documents | consenting users, their business partners | documents, read data, corrections | none outside the processors | until withdrawal or account deletion | EU only, no publication of content, provider only |
| A6 Emails to the provider (feedback, requests) | answer | Art. 6 (1) (b) or (f) | senders | email address, message | the provider's email provider | until settled, at most 12 months | |
| A7 Sign-in deletion requests | delete the sign-in account after an account deletion | Art. 6 (1) (c) with Art. 17 | former users | sign-in tenant and object ID | none | until the owner script has run (at most 30 days) | readable only by the app and the provider (database admin) |
| A8 Email inbox (only if switched on) | receive invoices by email for the user | Art. 6 (1) (b) | users | per email: time, counts of attachments, a hash of the Message-Id; the address only as a hash; signature tokens as hashes | Mailgun (Sinch), EU region | activity 90 days, replay-protection hashes 2 days, Mailgun's delivery logs 1 day (free plan) | sender, subject and body never stored; n8n keeps no run data |

## B. As processor (Art. 30 (2))

| Activity | Controller | Categories of processing | Data subjects | Data | Sub-processors | Transfers | Measures |
|---|---|---|---|---|---|---|---|
| B1 Processing the documents users upload | each user (business), under the AVV in the terms | store, read (XML, AI), validate, display, correct, export, delete | the users' suppliers and business partners and their contacts; the users' employees where named | names, addresses, contact details, tax and VAT IDs, bank details, invoice and payment details | Microsoft (Azure incl. Azure OpenAI, Entra External ID); Mailgun (Sinch, EU region: Belgium) for emails to an organisation's inbox, only if switched on (M6a) | none intended; Microsoft's safeguards under its DPA (Art. 46); Mailgun Technologies, Inc. states EU-U.S. DPF certification (Art. 45), and Sinch's DPA adds the SCCs (Art. 46) | TOMs (terms annex) |

## Change log

- 2026-12-03: first version (M5b, ADR-0027).
- 2026-12-07: A8 and Mailgun as a sub-processor for the email inbox (M6a, ADR-0031).
