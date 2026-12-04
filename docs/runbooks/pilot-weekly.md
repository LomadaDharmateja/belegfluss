# Runbook: a pilot week (M5c)

Once a week while the pilot runs (about 15 minutes), plus the sign-in deletions every second week. It needs
`az login` as the owner (the database's Entra admin) and Docker. Decisions:
[ADR-0028](../decisions/0028-pilot-onboarding-and-measurement.md). The pilot itself: [docs/pilot/](../pilot/README.md).

## 1. The report

```
scripts/azure/pilot-report.ps1 -Environment prod -NameSuffix <sfx> -ExcludeObjectIds <your sign-in object ID(s)>
```

**Your object ID** is in the prod sign-in tenant: Entra admin center → Users → your account → Object ID. Leave out
every account of yours, so your own uploads never count as pilot use.

**What the report gives:**
- **The read-only session:** it can't change anything.
- **No identities:** names, file names, amounts and per-organisation rows are never printed.
- **No samples:** the sample invoices are always left out.

**Where it goes:** save the output as `docs/pilot/reports/YYYY-MM-DD.md`, in a code block, with one line on what
changed. Publish totals only:
- With 3–5 users, a single small count can point at one person, e.g. "research consent: 1".
- When in doubt, keep that row out of the public file.

**The acceptance criterion** is the row `organisations | processed a real document` (≥ 3).

## 2. The dashboard (Azure portal → Workbooks → Belegfluss, prod)

**Read:**
- **"Pilot: organisations … per week"** and **"processed documents per week":** telemetry includes the samples and
  your own uploads, so the report is the exact count.
- **"Document jobs per day, by outcome"** and **"Failures":** anything new?

**Uptime for the week:**
- **The success rate of real requests:**
  `AppRequests | where AppRoleName == "belegfluss-api" and Name != "GET /health" | summarize ok = countif(toint(ResultCode) < 500), all = count()`
- **The probe:** `gh run list --workflow uptime.yml --limit 30`, successful runs out of all runs. GitHub skips
  scheduled runs, so say how many ran.

Screenshots for the final report go to `docs/milestones/evidence/` (no document content is visible in the workbook).

## 3. Failed documents

The report lists failed documents by reason code (e.g. `processing.gave_up`). For a new one:
- **Find the trace** in Application Insights by its document ID: the "Failures" panel, then the
  [alerts runbook](alerts.md).
- **The cause is ours** (a validator start, an AI timeout): write an incident in `docs/incidents/` if a user noticed
  it, or it happened more than once.
- **Tell the user if it was theirs:** that document can simply be uploaded again, after deleting the failed one on
  its page.

## 4. Cost

Cost Management → the subscription, this month. Note the number in the weekly report. Expected: cents for AI tokens
(about $0.0054 per PDF or photo, M3), everything else about €0. The €10 budget alert still emails at 50 % and 100 %.

## 5. Every second week: sign-in deletions

`scripts/azure/signin-deletions.ps1 -Environment prod …`: see [data requests](data-requests.md). The privacy policy
promises 30 days.

## 6. Feedback

**Footer emails** (the Impressum address): answer within a few days. Write one anonymous line per message in
[docs/research/pilot-feedback.md](../research/pilot-feedback.md): the participant code, what, and what you did.

**After 2 weeks:** send the five follow-up questions ([pilot §3](../pilot/README.md#3-after-2-weeks-five-questions-message-or-a-short-call)).
