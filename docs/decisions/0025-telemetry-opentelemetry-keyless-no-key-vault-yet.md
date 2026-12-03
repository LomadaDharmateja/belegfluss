# ADR-0025: Telemetry: OpenTelemetry to Application Insights, keyless; Key Vault waits for a real secret

- **Status:** Accepted (2026-12-02, with the owner)
- **Date:** 2026-12-02
- **Milestone:** M5a
- **Supersedes:** [ADR-0021](0021-keyless-runtime-shared-free-tier-database.md) in one point. ADR-0021 expected
  the Application Insights connection string to be the first secret-like value, and so the reason for Key Vault in
  M5. With Entra ID sign-in, telemetry needs no secret, so Key Vault waits.

## Context

Before real users arrive (M5c), the owner must learn about problems before users report them. Until M5a:
- Container Apps wrote console logs to Log Analytics.
- The only alert was the budget.
- There were no traces, no view of calls to other services (validator, Azure OpenAI, storage, database), and no
  numbers on AI use.

**Constraints:**
- **No invoice content, names or file names** in logs or traces (ARCHITECTURE §7).
- **Keyless everywhere** (ADR-0021).
- **Careful path:** about €12–15 for the whole project (docs/COSTS.md).
- **Simple code:** one way to do it, well-known libraries.

## Options

**Telemetry library:**
1. **Microsoft OpenTelemetry Distro** (`microsoft-opentelemetry` 1.6.0):
   - Production/Stable on PyPI, supports Python 3.14.
   - Microsoft's advice for new apps: "Use the Microsoft OpenTelemetry Distro".
   - Bundles FastAPI, httpx/httpx2, Azure SDK, logging and GenAI instrumentations.
2. **Azure Monitor OpenTelemetry Distro** (`azure-monitor-opentelemetry` 1.8.12): still supported, the older line.
3. **Console logs only, with log search alerts:** no new dependency, but no traces and no dependency view. Each log
   alert costs €0.46 a month at a 15-minute frequency.

**Ingestion sign-in:**
1. **Connection string only.** Microsoft: "Ikey unique identifiers aren't security tokens or security keys", but
   anyone who has it can send fake telemetry.
2. **Microsoft Entra ID:**
   - The app's managed identity gets "Monitoring Metrics Publisher" on the Application Insights resource.
   - Local (key) authentication is switched off, so only Entra-authenticated telemetry is accepted.
3. **Option 1 plus Key Vault for the connection string:** protects a value that isn't secret. That is a layer
   without a purpose under our simple-code rule.

**Alerts:**
- **Metric alerts:** €0.0912 per monitored time series a month, with the first 10 free.
- **Log search alerts:** €0.46 a month and up, per rule.

**Uptime check:**
1. **Azure standard availability test:**
   - €0.0005 per run (Azure retail price list, North Europe, 2026-12-02).
   - Microsoft's default is every 5 minutes, and it recommends at least 5 locations. That is about €21 a month.
   - Pings that often would keep the scale-to-zero apps awake beyond the free compute grant.
2. **GitHub Actions probe every 6 hours:**
   - Free in a public repository.
   - A failed run emails the owner.
   - It wakes each app 4 times a day.

## Decision

- **The Microsoft OpenTelemetry Distro**, set up in `apps/api/src/belegfluss/telemetry.py`. It starts only when
  `APPLICATIONINSIGHTS_CONNECTION_STRING` is set, which happens only in Azure, so it is off locally and in CI.
  - **Every library the distro can instrument is switched on or off on purpose.** A test fails when a new distro
    version adds one.
    - **On:** FastAPI, httpx2 and the Azure SDK.
    - **Added:** psycopg (v3) instrumentation, because the distro bundles only psycopg2.
    - **Off:** OpenAI. Its instrumentation covers chat completions and embeddings, but Belegfluss uses the
      Responses API, so it would record nothing. Model, tokens and seconds are recorded as span attributes
      instead; the pipeline already measures them.
  - **Live metrics off.** Nobody watches them, and they are one less connection to sign in.
- **Entra ID sign-in, key ingestion off.** The connection string is a plain app setting (it isn't secret).
  **Key Vault waits for the first real secret**, expected with email ingestion in M6.
- **One span per document job** ("process document", kind consumer).
  - It joins the trace of the upload that sent it: the queue message carries the W3C `traceparent`, which is made
    of random IDs. So one trace shows request, queue, worker, validator, AI and database.
  - **Attributes are an allowlist:** document and organisation IDs, delivery number, outcome, source, status, and
    AI model, tokens and seconds.
  - **Never** file names, amounts, supplier names or exception messages. Exception *types* only, because a message
    could contain document text.
- **ERROR means "a person should look".** It covers an unreadable message, giving up after retries and an
  unexpected exception. Expected outcomes stay at INFO or WARNING.
- **Four metric alerts per environment**, each over 15 minutes, checked every 5 minutes. They email the owner
  through one action group (shared stack):
  - failed requests (including failed jobs, excluding 4xx client errors) > 3
  - failed dependencies > 3
  - exceptions > 3
  - error-level log records > 0
- **A workbook as the dashboard,** in Terraform: requests, API latency, jobs per day, AI tokens, dependencies,
  failures, replicas.
- **The GitHub Actions uptime probe** (`.github/workflows/uptime.yml`).
- **No browser telemetry for now.** The JavaScript SDK sets cookies, which needs consent, so M5b decides it
  together with the consent work.

**Corrected 2026-12-03, after the first data from dev** (same decision; the build was wrong in six places):
- **FastAPI is instrumented per app** (`instrument_api`), not by the distro. The distro replaces the `FastAPI`
  class, but `main.py` had imported the class before, so the API was never wrapped. FastAPI's own built-in
  telemetry (FastAPI 0.165+) switched itself on instead. It ignored the health-check exclusion and added 3 internal
  spans per request, and its log records include exception messages. It is now switched off. No log record or
  exception from it had reached Application Insights (checked).
- **Health checks aren't traced.** The exclusion is in code; the app setting is gone.
- **The worker's idle queue polls aren't traced,** and at start the worker checks before it creates a queue. In
  8 minutes, health checks and empty polls had made about 1,000 rows, and each worker start counted two "failed"
  calls (the queue already existed).
- **The failed-requests alert excludes 4xx answers.** Application Insights counts every 4xx as a failed request,
  so internet scanners alone would have set it off.
- **Every trace is kept** (`OTEL_TRACES_SAMPLER=microsoft.fixed_percentage`, ratio 1.0, set as defaults in
  `telemetry.py`).
  - **What went wrong:** the distro's default is a rate-limited sampler: 5 traces per second, measured over 0.1 s.
    It also decides for spans whose parent is remote, like a job whose parent came in a queue message.
  - **Effect:** after a worker started, a burst of spans made it drop the first document jobs, each with all its
    calls. In the walkthrough, 2 of 3 job spans were missing. A test kept 1 of 51 spans before the fix.
- **The API's console no longer logs every Azure SDK HTTP request** (logger `azure` at WARNING, as in the worker
  and the sweep).
  - These lines were more than half of the API's console log, mostly the telemetry exporter's own uploads.
  - Credentials appeared as `REDACTED`, and no document data was found in them.
- **Regression tests** in `tests/test_telemetry.py` now go through `create_app`'s real telemetry path. The earlier
  privacy test had passed on FastAPI's own spans.

**Added 2026-12-03, after the alert drill** (same decision; one setup step was missing):
- **The action group's email address must be verified** with a one-time code within 30 minutes of saving the
  group. "An unverified receiver can't receive alert or test notifications" ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/action-groups)).
- **The drill found it:** the alerts fired and the action group ran, but no email arrived.
- **Fixed by:** a step in the setup guide and a runbook check
  ([drill record](../incidents/2026-12-03-drill-validator-down-on-dev.md)).

## Consequences

**Good:**
- One trace per document across five services, with no secret anywhere.
- **The privacy claim is tested** (`tests/test_telemetry.py`). A file name and invoice carrying a marker go through
  upload, validator, AI and database, and the marker appears in no span or log record.
- **About €0 a month:**
  - Data shares the workspace's daily cap (0.08 GB) inside the free 5 GB a month.
  - 8 alert time series fit in the 10 free.
  - The probe costs nothing.

**Watch:**
- **Telemetry pauses for the rest of a day when the daily cap is reached.** The workbook would show the gap.
- **Library spans record what those libraries record:**
  - URL paths and query strings (the only query parameters are the export's date range)
  - SQL text with placeholders
  - exception messages of unexpected library errors

  The test covers the normal paths. A database error message that quotes a value is a remaining risk; database
  keys are IDs and hashes.
- **The probe sees only what happens every 6 hours.** Uptime between probes comes from real requests.
- **Thresholds are first guesses,** to tune with pilot traffic (M5c).

**Interview angle:**
- A keyless design means Key Vault was not needed yet, and that is a decision, not a gap.
- Distributed tracing across a queue with W3C trace context.
- A test that proves the privacy rule.

## Sources

- Microsoft OpenTelemetry Distro, enable for Python (which distro for new apps):
  https://learn.microsoft.com/en-us/azure/azure-monitor/app/opentelemetry-enable?tabs=python
- Microsoft Entra authentication for Application Insights (role, `DisableLocalAuth`, user-assigned identity):
  https://learn.microsoft.com/en-us/azure/azure-monitor/app/azure-ad-authentication?tabs=python
- Connection strings ("Ikey unique identifiers aren't security tokens or security keys"):
  https://learn.microsoft.com/en-us/azure/azure-monitor/app/connection-strings
- Availability tests (default frequency 5 minutes, at least five recommended locations):
  https://learn.microsoft.com/en-us/azure/azure-monitor/app/availability
- Container Apps billing (free grant per subscription and month, no charge at zero replicas):
  https://learn.microsoft.com/en-us/azure/container-apps/billing
- Prices: Azure Retail Prices API, `serviceName eq 'Azure Monitor'`, EUR, read 2026-12-02 (metric alert time
  series €0.0912 a month after 10 free; log alert at 15 minutes €0.4558; standard web test run €0.0005).
- PyPI metadata: `microsoft-opentelemetry` 1.6.0 (2026-11-06), `opentelemetry-instrumentation-openai-v2` (content
  not captured by default; only chat completions and embeddings are wrapped).
