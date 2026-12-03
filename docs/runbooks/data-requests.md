# Runbook: data requests (export, deletion, sign-in accounts)

Users do most of this themselves (Settings → Your data, ADR-0027). This page covers the rest. The legal deadline
for an answer is **one month** (Art. 12 (3) GDPR).

## Every two weeks while the pilot runs: delete sign-in accounts

When someone deletes their account, the app deletes their data at once, but their sign-in account (email, display
name) in the Entra External ID tenant stays until this runs. The privacy policy promises "within 30 days".

```
az login                                                          # owner, the database's Entra admin
az login --tenant <sign-in tenant ID> --allow-no-subscriptions     # the External ID tenant (prod or dev)
scripts/azure/signin-deletions.ps1 -Environment prod -NameSuffix <sfx> -SigninTenantId <sign-in tenant ID> -ListOnly
scripts/azure/signin-deletions.ps1 -Environment prod -NameSuffix <sfx> -SigninTenantId <sign-in tenant ID>
```

It asks before each account, deletes it from the tenant and from its recycle bin, then removes the request. It
prints object IDs only.

## Someone asks by email

| Request | What to do |
|---|---|
| "Send me my data" (Art. 15, 20) | Point them to Settings → Your data → Download. If it is over 500 documents or 200 MB, export by period from the inbox, or ask Claude for a one-off script. Their email address and display name are in the sign-in tenant (Entra admin center → Users). |
| "Delete my data" (Art. 17) | Point them to Settings → Your data → Delete account. If they can't sign in any more: find their sign-in object ID in the tenant, find the user by `idp_object_id`, and delete with the same steps as the app (a one-off script, reviewed first). |
| "Delete one document" | Not in the app yet. Delete the `documents` row (it cascades) and its blob, then note it in the project log. |
| Correction (Art. 16) | Invoice data: the user corrects it in the review step. Display name: in the sign-in tenant. |
| Withdraw research consent | Settings → Your data, or set it on their behalf; remove their documents from any test or training set. |

Write down each request (date, kind, done) in the project log, without names.

## If something went wrong

A deletion whose blob cleanup failed is finished by the sweep within 15 minutes. Check the worker or sweep logs
for "removed the files of N deleted organisation(s)", or the warning "blob folders without an organisation" if more
than 10 were found.
