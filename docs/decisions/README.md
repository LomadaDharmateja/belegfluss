# Architecture Decision Records

Format and rules: [ADR-0001](0001-record-architecture-decisions.md).

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record decisions as short ADRs | Accepted |
| [0002](0002-plain-monorepo-layout.md) | Plain-folder monorepo with native tooling (uv, pnpm) | Accepted |
| [0003](0003-auth-entra-external-id.md) | Sign-in with Microsoft Entra External ID from M1 (EU data location confirmed in M1) | Accepted |
| [0004](0004-jobs-storage-queue-with-db-status.md) | Background jobs: Azure Storage Queue + DB status as source of truth | Accepted |
| [0005](0005-validator-as-internal-daemon.md) | Official KoSIT validator as an internal-only daemon container | Accepted |
| [0006](0006-deterministic-first-llm-boundary.md) | Deterministic first; LLM only for unstructured documents | Accepted |
| [0007](0007-container-apps-first-aks-later.md) | Container Apps in M4, AKS in M8 (time-boxed) | Accepted |
| [0008](0008-test-data-sourcing-and-licensing.md) | Test data: fetch pinned official suites, generate our own, never commit unlicensed samples | Accepted |
| [0009](0009-accountant-export-zip-and-csv-first.md) | Accountant export: ZIP of originals + CSV summary first | Accepted |
| [0010](0010-web-i18n-next-intl-without-url-locale.md) | Web i18n with next-intl, language not in the URL | Accepted |
| [0011](0011-typed-api-contract-openapi.md) | OpenAPI is the contract; web client types are generated, drift fails CI | Accepted |
| [0012](0012-persistence-sync-sqlalchemy-and-real-db-tests.md) | Sync SQLAlchemy 2.1 + psycopg 3 + Alembic; tests against real PostgreSQL | Accepted |
| [0013](0013-tenancy-org-scoped-routes.md) | Organisation-scoped routes with one membership check (RLS in M9) | Accepted |
| [0014](0014-read-xml-with-official-kosit-transform.md) | Read e-invoice XML with the official KoSIT step-1 transform (Saxon), not own parsers | Accepted |
| [0015](0015-store-results-as-summary-columns-plus-jsonb.md) | Store read invoices as summary columns + JSONB; findings in their own table | Accepted |
| [0016](0016-ai-extraction-azure-openai-verified-by-code.md) | Plain PDFs and photos read by Azure OpenAI gpt-5.4-mini (EU Data Zone, keyless), verified by code, always reviewed | Accepted |
| [0017](0017-review-approval-and-export.md) | Correct only AI-read fields; approve with an explicit override for errors; export only approved documents | Accepted |
| [0018](0018-evaluation-dataset-metrics-and-gate.md) | Evaluate AI reading on a versioned labelled set; gate PRs by replaying recorded answers | Accepted |
| [0019](0019-ci-to-azure-with-oidc-managed-identity.md) | GitHub Actions signs in to Azure with OIDC and a user-assigned managed identity | Accepted |
| [0020](0020-terraform-layout-state-and-who-applies.md) | Terraform in three stacks; the owner applies shared parts, the pipeline applies environments | Accepted |
| [0021](0021-keyless-runtime-shared-free-tier-database.md) | Keyless runtime, scale to zero, one shared free-tier database for dev and prod (supersedes one point of 0007) | Accepted |
| [0022](0022-release-pipeline-build-once-deploy-dev.md) | Release pipeline: test, build once, scan, push, deploy dev, smoke test | Accepted |
| [0023](0023-public-repository.md) | Make the repository public: MIT, history kept, ID logs removed, identifiers masked | Accepted |
| [0024](0024-prod-own-sign-in-and-ai-shared-server.md) | Prod gets its own sign-in tenant and AI account; it shares the database server and registry | Accepted |
| [0025](0025-telemetry-opentelemetry-keyless-no-key-vault-yet.md) | Telemetry: OpenTelemetry to Application Insights, keyless; Key Vault waits for a real secret (supersedes one point of 0021) | Accepted |
| [0026](0026-terraform-rewrites-worker-queue-rule.md) | Terraform rewrites the worker's identity-based queue rule on every apply (replaces the M4a ignore workaround) | Accepted |
| [0027](0027-data-rights-and-legal-pages-for-the-pilot.md) | Data rights and legal pages for the pilot: export, account deletion (database first, blobs after, sweep as safety net), terms gate with the AVV, optional research consent, Impressum at runtime, no browser telemetry | Accepted |
| [0028](0028-pilot-onboarding-and-measurement.md) | The pilot: onboarding without interviews (owner), the Azure address kept, a read-only aggregate report (samples and the owner left out), AI accuracy from corrections with consent only, single-document deletion file-first | Accepted |
| [0029](0029-build-before-recruiting-pilot-paused.md) | Finish the build milestones first; the pilot is paused and recruited later with public posts (owner; amends the timeline of 0028) | Accepted |
| [0030](0030-n8n-headless-workflows-from-git-key-vault.md) | n8n behind the scenes (licence checked): headless, workflows baked from git into the image, scale to zero, one secret from Key Vault | Accepted |
| [0031](0031-inbound-email-forwarding-address.md) | Invoices by email: a secret, hashed, rotatable forwarding address per organisation; Mailgun EU → n8n → API; signature, replay binding, caps and dedupe in the API | Accepted |
| [0032](0032-email-out-azure-communication-services.md) | Email out: the API sends with Azure Communication Services (keyless, a narrow custom role); double opt-in; a daily note and the accountant's monthly link; tokens only in URL fragments | Accepted |
| [0033](0033-fine-tune-on-kaggle-serve-on-serverless-gpu.md) | Fine-tune Qwen3-VL-2B on Kaggle, publish it on Hugging Face, serve it with vLLM on a serverless GPU | Accepted (decision 5 superseded by 0034) |
| [0034](0034-comparison-on-kaggle-no-azure-gpu-quota.md) | The M7 comparison runs on Kaggle: the subscription has no serverless GPU quota (supersedes decision 5 of 0033 for M7) | Accepted |
| [0035](0035-open-model-not-in-prod.md) | The fine-tuned open model stays out of production: it ties `gpt-5.4-mini` on new layouts, its mistakes aren't caught, and it is slower and dearer | Accepted |
| [0036](0036-aks-rehearsal-next-to-dev.md) | AKS as a time-boxed rehearsal next to dev (20 h, €6): Envoy Gateway, cert-manager on the owner's domain, KEDA with its own read-only identity, helm only in CI | Accepted |
| [0037](0037-aks-torn-down-container-apps-stay.md) | AKS is torn down after the rehearsal (about €160 a month idle against €0); dev and prod stay on Container Apps; the chart, Terraform and workflows rebuild it in about 12 minutes | Accepted |
| [0038](0038-row-level-security-fail-closed.md) | Row-level security on every organisation's data: one app role, the scope set per transaction (`app.scope`, `app.org_ids`), forced on the owner, failing closed; the whole test suite runs as the owner | Accepted |
| [0039](0039-network-exposure-accepted-until-paying-users.md) | The database's public endpoint (Entra-only) and the validator's environment-wide reach are accepted until there are paying users (private networking would cost about €7 a month per endpoint) | Accepted |
| [0040](0040-renamed-to-invoklar-before-launch.md) | The product is renamed Invoklar before the public launch: "Belegfluss" is used by another company in the same field. Users and readers see the new name; the repo, code and Azure keep "belegfluss" | Accepted |
