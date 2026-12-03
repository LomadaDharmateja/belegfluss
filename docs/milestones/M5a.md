# M5a — Operations: keyless telemetry, alerts, dashboard, runbooks, incidents

> **Status:** done (2026-12-03). The [alert drill](../incidents/2026-12-03-drill-validator-down-on-dev.md) found that
> the alert email address had never been verified; it is verified now, and a test alert arrived.
> PRs [#20](https://github.com/LomadaDharmateja/belegfluss/pull/20) (build),
> [#21](https://github.com/LomadaDharmateja/belegfluss/pull/21) (worker update),
> [#22](https://github.com/LomadaDharmateja/belegfluss/pull/22) and
> [#23](https://github.com/LomadaDharmateja/belegfluss/pull/23) (fixes from the first real data). Decisions:
> [ADR-0025](../decisions/0025-telemetry-opentelemetry-keyless-no-key-vault-yet.md) (telemetry, with a dated
> correction), [ADR-0026](../decisions/0026-terraform-rewrites-worker-queue-rule.md) (worker queue rule). Runbook:
> [alerts](../runbooks/alerts.md). Incidents: [docs/incidents/](../incidents/).

## Like I'm 10

Belegfluss now keeps a diary of everything it does, without writing down anything from the invoices.
- **Every upload has its own page in the diary:** "received at 10:05, put in the queue, the worker picked it up, asked
  the checker, asked the AI, done in 3 seconds".
- **If something breaks, I get an email,** for example when the checker can't be reached or a document fails 5
  times.
- **A dashboard shows** how many documents came in, how long things take, and how many AI words were used.
- **When something goes wrong,** I write down what happened and what I'll change, without blaming anyone.

The diary itself had mistakes at first: it wrote down far too much noise, and it skipped some pages. Real data showed
both, and I fixed them.

## Technical

### What was built

| Part | How | Where |
|---|---|---|
| Telemetry | Microsoft OpenTelemetry Distro, started only when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set (Azure only) | `apps/api/src/belegfluss/telemetry.py` |
| Sign-in to ingestion | The app's managed identity, "Monitoring Metrics Publisher" role; key-based ingestion off (`DisableLocalAuth`) | `infra/environment/monitoring.tf` |
| API requests | One span each, from OpenTelemetry's FastAPI instrumentation per app. Health checks excluded; FastAPI's own built-in telemetry off | `instrument_api`, `main.py` |
| Dependencies | httpx (validator, Azure OpenAI), Azure SDK (blob, queue; not the worker's idle polls), psycopg (SQL with placeholders) | `INSTRUMENTED` |
| Document jobs | One span per job ("process document", consumer). The queue message carries the W3C `traceparent`, so upload and processing are one trace | `worker.py`, `queue.py` |
| Allowlist on the job span | document and organisation IDs, delivery, outcome, source, status, AI model, tokens, seconds; exception *types* only | `describe_document` |
| Sampling | every trace (fixed percentage 100 %); the daily log cap bounds the cost | `SAMPLING` |
| Alerts | 4 metric alerts per environment (15 min window, every 5 min) to one email action group: failed requests (4xx excluded) > 3, failed dependencies > 3, exceptions > 3, error-level logs > 0 | `monitoring.tf`, `infra/shared/main.tf` |
| Dashboard | Workbook per environment: requests, API latency, jobs by outcome, documents, AI tokens, dependencies, failures, replicas | `infra/environment/workbook.json` |
| Uptime | GitHub Actions probe every 6 hours (web `/`, API `/health`); a failed run emails the owner | `.github/workflows/uptime.yml` |
| Runbooks, incidents | One section per alert with the first queries; blameless incident template | `docs/runbooks/alerts.md`, `docs/incidents/` |

### What one document looks like (prod, 2026-12-03)

One trace for the synthetic PDF, in order:
1. `POST /orgs/{org_id}/documents` (API)
2. database (6 queries), blob upload, queue send
3. `process document` (worker): outcome `done`, source `ai`, `gpt-5.4-mini`, 2,090 input and 404 output tokens,
   3.24 s
4. blob download, the call to prod's Azure OpenAI account, database (12 queries), queue delete

The official XML's trace holds both attempts:
- the first, while the validator started from zero: outcome `retry`, one failed validator call, one warning
- the second: outcome `done`

### Results (evidence)

| Check | Result | Evidence |
|---|---|---|
| Keyless ingestion | Application Insights `DisableLocalAuth = true` on dev and prod; the app identity has Monitoring Metrics Publisher | `az` read-backs, 2026-12-03 |
| Alerts and dashboard exist | 4 alerts enabled per environment, each with the action group; 1 workbook each | same |
| Privacy, dev walkthrough | 0 of 2,160 telemetry and log rows contain the file names, company name, invoice number, amount or a bearer token | KQL over all App Insights tables plus console and system logs, 10:00–10:15 UTC |
| Privacy, prod walkthrough | 0 of 1,064 rows | same query on prod, 11:00–11:06 UTC |
| Privacy, in tests | a marker in file names, XML and AI answer appears in no span or log record; job span attributes ⊆ the allowlist | `tests/test_telemetry.py` |
| Noise | after the fixes: no health-check spans, no idle polls, no Azure SDK request dumps in the console | KQL, dev and prod, 2026-12-03 |
| No dropped jobs | prod walkthrough: 3 of 3 job spans present (before the sampling fix, dev lost 2 of 3) | KQL, 2026-12-03 |
| Tests | API 267 passed, 1 skipped (the live AI test); ruff, mypy clean; CI green on every PR | PR #23 |
| Uptime probe | green on dev (09:45) and on prod (11:08) | workflow `uptime` |
| Alert drill | validator off on dev: `error-logs` and `failed-dependencies` fired 3–5 minutes after their thresholds, the other two stayed quiet, and both resolved by themselves; the action group ran 4 times. **No email arrived:** the address had never been verified (one-time code, new Azure rule). After verification, the test alert arrived within seconds (22:52 UTC) | [drill record](../incidents/2026-12-03-drill-validator-down-on-dev.md) |
| Cost | about €0: data inside the free 5 GB a month, 8 alert time series inside the 10 free | [COSTS.md](../COSTS.md) |

### Changes from the plan

- **OpenAI instrumentation off.** It covers chat completions and embeddings, but Belegfluss uses the Responses API.
  Model, tokens and seconds are span attributes instead.
- **Uptime from GitHub, not an Azure availability test.** I first said about €0.36 a month; the real figure with
  Microsoft's defaults is about €21. The GitHub probe is free.
- **Key Vault waits** for the first real secret: telemetry needs none (ADR-0025).
- **Six corrections after the first data from dev** (ADR-0025's dated note):
  - FastAPI instrumented per app
  - FastAPI's own telemetry off
  - no health checks
  - no idle polls
  - every trace kept
  - 4xx answers excluded from the failed-requests alert
- **The worker's queue rule is rewritten on every apply** (ADR-0026). It replaces an M4a workaround that broke at the
  first worker update.

### What broke and what I learned

1. **The first release refused the worker update** ([incident](../incidents/2026-12-02-dev-release-refused-worker-update.md)).
   The azurerm provider can't keep an identity on a queue scale rule. A workaround that ignored the rule was
   checked against drift, but never against an update. Learned: a clean `terraform plan` proves nothing about an
   ignored attribute.
2. **The test passed on the wrong code path.**
   - **What happened:** `main.py` imported `FastAPI` before the distro patched the class, so the standard
     instrumentation never wrapped the app. FastAPI 0.165's own telemetry switched itself on instead.
   - **Why the test missed it:** the privacy test set up its own instrumentation and passed on FastAPI's spans.
   - **Learned:** the test fixture must go through the production setup path.
3. **About 1,000 noise rows in 8 minutes, and two false alerts in waiting:**
   - each worker start counted 2 "failed" `create_queue` calls
   - every 401 or 404 counted as a failed request

   I found them in the first real data, not in tests. Now 4 regression tests cover them.
4. **The default sampler dropped whole jobs.**
   - **What happened:** the distro's default is rate-limited, 5 traces per second measured over 0.1 s. It also
     decides for spans with a remote parent, so a burst after a worker started dropped the first jobs with all their
     calls.
   - **Test:** the real setup kept 1 of 51 spans before the fix.
   - **Learned:** for a small app, keep everything and let the cap bound the cost.
5. **The API's console logged every Azure SDK request with headers.** That was 278 KB in 15 minutes, mostly the
   exporter's own uploads. The worker had the fix; the API didn't.
6. **A flaky test** (1 in 4 runs) had been there before M5a: Azurite's visibility timing. It now waits for the
   message.
7. **The alert drill found that no alert email could arrive** ([drill record](../incidents/2026-12-03-drill-validator-down-on-dev.md)).
   - **What happened:** both alerts fired and Azure ran the action group, but Azure Monitor now delivers email only
     to addresses verified with a one-time code within 30 minutes of saving the action group. That code had expired
     unused.
   - **Why the read-backs missed it:** the receiver showed "Enabled", and the docs name no property for the
     verification status.
   - **Learned:** only an email that really arrives proves the path. Send a test notification after every change to
     the receivers.

### What M5a can and cannot do

- **Can:**
  - follow one document across API, queue, worker, validator, AI and database
  - email the owner on failed calls, failed jobs, exceptions and error logs (verified address; test alert arrived)
  - show volume, latency and AI tokens per environment
  - keep invoice content out of all telemetry (tested, and searched in real data)
- **Cannot (yet):**
  - **browser telemetry:** it needs cookie consent, so M5b decides
  - **usage per user:** M5c, with the pilot
  - **paging or SMS:** email only
  - **tuned thresholds:** first guesses, to adjust with real traffic
  - **telemetry when the daily cap is reached:** it pauses until the next day

## For interviews

**Say it in 7 sentences:**
1. "Belegfluss sends OpenTelemetry traces, logs and metrics to Application Insights, signed in with a managed
   identity; key-based ingestion is switched off."
2. "One upload is one trace across API, queue, worker, validator, Azure OpenAI and PostgreSQL, because the queue
   message carries the W3C trace context."
3. "The worker's span has an allowlist of attributes: IDs, outcome and AI token counts, never file names or invoice
   content, and a test pushes a marked invoice through the whole system to prove it."
4. "Four metric alerts email me; each links to a runbook section with the first queries to run."
5. "The first real data showed my build was wrong in six places. The worst: the instrumentation never wrapped the
   app, and the default sampler dropped whole jobs."
6. "For each one I wrote a failing test first, and I also searched the real telemetry for invoice data: zero hits."
7. "I ran an alert drill by switching the dev validator off. The alerts fired, but no email arrived: Azure had
   started requiring a verified address, and nothing in the read-backs showed it. A drill is the only proof."

**Likely questions and good answers:**

- **Why OpenTelemetry and not the Application Insights SDK?** It's Microsoft's recommended path for new apps, and the
  instrumentation is vendor-neutral: the same code could export to another backend.
- **How do you keep personal data out of telemetry?**
  - Only allowlisted attributes on my own spans, and exception types instead of messages.
  - Libraries record no bodies or headers, and SQL keeps placeholders.
  - A test with a marker, plus a search in the real data.
  - The remaining risk is a library exception message quoting a value. It's named in the runbook.
- **Why metric alerts, not log alerts?** The first 10 time series are free, while a log alert costs about €0.46 a
  month each. They also react within minutes.
- **What did the sampler bug teach you?** Defaults are tuned for big apps. At low volume, a rate limiter that reacts
  to 0.1-second bursts drops the rare, important events. I keep everything and let the daily cap protect the cost.
- **How do you know your alerts work?**
  - I break something on purpose and wait for the email.
  - The first drill showed the alert rules were right but the email never came: the address needed a one-time-code
    verification that Azure had added that year.
  - The alert's history ("action group executed") separated "didn't fire" from "wasn't delivered" in minutes.
- **How would you scale this up?** Turn sampling back on (fixed percentage, consistent per trace), move noisy debug
  data to logs with retention limits, and alert on SLOs instead of raw counts.

## Claims audit (end of M5a)

Scope: README, ARCHITECTURE §7 and §8.2, ADR-0025, ADR-0026, runbook, COSTS (M5a), incidents, this document.

| # | Claim | Where | Status | Evidence / action |
|---|---|---|---|---|
| 1 | Telemetry signs in with a managed identity; key ingestion off | README, ARCHITECTURE §7, ADR-0025 | ✅ confirmed | `DisableLocalAuth = true`, role read back on dev and prod |
| 2 | No invoice content, file names or names in telemetry | ARCHITECTURE §7, ADR-0025, M5a | ✅ confirmed | test with a marker; KQL search: 0 of 2,160 (dev) and 0 of 1,064 (prod) rows |
| 3 | One trace per document across API, queue and worker | ADR-0025, M5a | ✅ confirmed | shared operation ID for upload and job, dev and prod |
| 4 | Every trace kept | ADR-0025, ARCHITECTURE §7 | ✅ confirmed | test (51 of 51); 3 of 3 job spans on prod |
| 5 | Alerts email the owner | ADR-0025, runbook | ✅ confirmed | the drill: alerts fire and the action group runs; after the address was verified, the action group's test alert arrived (2026-12-03 22:52 UTC). The next real alert or drill will show a real one ([drill record](../incidents/2026-12-03-drill-validator-down-on-dev.md)) |
| 6 | Severity values "3", "4" mean Error and Critical | `monitoring.tf` | ✅ confirmed | metric dimension values on dev ("1" for info records) |
| 7 | About €0 a month for monitoring | COSTS | ⚠️ caveat | estimate from list prices and free amounts; the bill will confirm |
| 8 | Thresholds fit | runbook | ⚠️ caveat | first guesses; tuned with real traffic |
| 9 | Remaining risk: library exception messages | ARCHITECTURE §7, runbook | ⚠️ caveat | the one exception seen ("timed out") had no data; not provable in general |

## Next

- **M5b, ready for users:** export and delete per user and organisation, Impressum and privacy policy, consent. Then
  the README links prod.
- **M5c, pilot:** first real users, usage numbers, tuned thresholds.
