# ADR-0030: n8n for automation: headless, workflows baked from git, scale to zero, secrets from Key Vault

- **Status:** Accepted (2026-12-07)
- **Date:** 2026-12-07
- **Milestone:** M6a
- **Related:**
  - [ADR-0021](0021-keyless-runtime-shared-free-tier-database.md): keyless runtime
  - [ADR-0025](0025-telemetry-opentelemetry-keyless-no-key-vault-yet.md): Key Vault waits for a real secret
  - [ADR-0031](0031-inbound-email-forwarding-address.md): the first workflow

## Context

- **M6 automates email in and out** with n8n: ingestion, reminders, the accountant export. PLAN.md asked for an ADR
  on n8n's licence first (risk L4, ARCHITECTURE §10.9).
- **The hosting constraints:**
  - a budget of about €12–15 for the whole project
  - every app scales to zero
  - the database server allows Entra sign-in only, with no passwords
  - no invoice content in logs

## Facts checked (2026-12-07)

**The licence ([n8n licence FAQ](https://docs.n8n.io/n8n-community-license/community-license/license-faq)):**
- **Licence name:** the self-hosted "Community license" is officially the Sustainable Use License.
- **"Internal business purpose"** includes use "within your organization or product where people outside of your
  business can receive or see what your workflows produce".
- **Allowed:**
  - "Use n8n behind the scenes in your own product, where users can use and trigger the automations you built."
  - "Triggering or executing pre-built workflows via API or webhooks is fine."
- **Not allowed:**
  - letting end users build or configure their own workflows
  - collecting users' credentials to act on their accounts
  - white-labelling n8n
- **Charging:** a paid document-processing product "may sit in gray territory". The FAQ says to ask license@n8n.io.

**n8n itself:**
- **Version:** 3.4.4 is the current stable release, published 2026-12-04
  ([releases](https://github.com/n8n-io/n8n/releases)).
- **Settings and commands:**
  - `N8N_DISABLE_UI` turns the editor off.
  - `N8N_BLOCK_ENV_ACCESS_IN_NODE` defaults to `true`.
  - `import:workflow` deactivates what it imports, and `publish:workflow --id` activates it again.
  - Sources:
    [deployment variables](https://docs.n8n.io/deploy/host-n8n/configure-n8n/basic-configuration/use-environment-variables/deployment.md),
    [security variables](https://docs.n8n.io/hosting/configuration/environment-variables/security/),
    [CLI](https://docs.n8n.io/hosting/cli-commands/).
- **Database:** SQLite by default; Postgres needs a password
  ([database variables](https://docs.n8n.io/hosting/configuration/environment-variables/database/)).

**Container Apps (North Europe, from the Azure Retail Prices API):**
- **Rates:** idle vCPU and memory cost €0.000003 per second; active vCPU costs €0.000022.
- **Free grant:** 180,000 vCPU-s and 360,000 GiB-s a month.
- **Always on:** n8n at 0.5–0.75 vCPU would cost about €4–6 a month per environment.

**Spike (2026-12-07, local Docker, `n8nio/n8n:3.4.4`):**
- **Baking the workflows into the image works:** `import:workflow` plus `publish:workflow` at `docker build` time.
- **Importing a credential at build time fails:** "No active encryption key found", even with
  `N8N_ENCRYPTION_KEY` set.
- **Cold start:** from `docker run` to the first webhook answered with 200 took **15.5 s**.
- **Memory when idle:** about **750 MiB** (n8n plus its JavaScript task runner).
- **Deprecation warning:** internal task-runner mode is deprecated in favour of an external runner.

## Options

1. **n8n Cloud.**
   - **No:** paid, the data lives outside our Azure, and it adds another processor.
2. **Self-hosted, always on, Postgres, with the editor in the cloud.**
   - **The standard setup, but no:**
     - €4–6 a month per environment
     - password authentication on an Entra-only database server
     - an editor on the internet
3. **Self-hosted, headless, workflows baked from git, scale to zero** (chosen).
4. **No n8n,** with the automation written in Python.
   - **Possible, but no:** n8n is a gap in the job postings this project answers, and the licence allows this use.

## Decision

**Option 3.**
1. **The image** is `automation/n8n/Dockerfile`.
   - **Base:** `n8nio/n8n:3.4.4`, pinned by digest.
   - **Built in:** it copies `automation/n8n/workflows/*.json` and runs `import:workflow` plus `publish:workflow`.
   - **The result:** the image carries a ready SQLite database. Startup does no imports, and no database password
     exists.
   - **Git is the source of truth:** a workflow changes only through a pull request.
2. **No editor in the cloud:** `N8N_DISABLE_UI=true`.
   - Workflows are edited locally with `compose.automation.yaml` (which has the editor) and exported back to git with
     `scripts/n8n/export-workflows.sh`.
3. **No data kept in n8n:**
   - `EXECUTIONS_DATA_SAVE_ON_SUCCESS=none` and `EXECUTIONS_DATA_SAVE_ON_ERROR=none`, so no attachment or header is
     stored.
   - Logs at `warn`.
   - No telemetry to n8n: diagnostics, version notifications, templates and personalisation are off.
4. **Container app `automation`:**
   - **Ingress:** external, because the mail service must reach it.
   - **Replicas:** 0–1. SQLite allows one writer, and one replica is plenty.
   - **Size:** 0.75 vCPU and 1.5 GiB. The spike measured about 750 MiB when idle, so 1 GiB would leave no room for
     attachments.
   - **A cooldown of about 15 minutes:** a cold start can't fail twice in a row. If the first delivery of an email
     times out, it still wakes n8n, and the mail service's retry 10 minutes later finds it warm.
5. **Secrets come from Key Vault,** the first Key Vault in the project, as ADR-0025 anticipated.
   - **The vault:** one per environment, with RBAC and soft delete.
   - **How apps read it:** Container Apps reads secrets through the app's managed identity and exposes them as env
     vars.
   - **No secret value goes through Terraform or git:** `scripts/azure/automation-secrets.ps1` generates the values
     or asks for them with a hidden prompt.
6. **n8n holds exactly one secret:** the automation key, which it sends to the API.
   - **How:** an env var read in an expression (`N8N_BLOCK_ENV_ACCESS_IN_NODE=false`), because credentials can't be
     baked (see the spike).
   - **Accepted risk:** any expression could read the env. The only expressions are the reviewed ones in git, and
     there is no editor.
   - **Everything else that needs a secret or state stays in the API:** checking the mail service's signature and
     remembering replayed tokens (ADR-0031). n8n is stateless.
7. **Its own identity,** `id-belegfluss-automation-<env>`, may read only its secret. It has no storage, queue or AI
   roles.
8. **The licence:**
   - n8n runs only behind the scenes. Users trigger pre-built workflows by sending email; they never see or configure
     n8n.
   - **Before Belegfluss charges anything:** ask license@n8n.io (recorded under risk L4).

## Consequences

- **€0 at rest.** A received email wakes n8n for about 15 minutes, roughly 700 vCPU-s, which fits the free grant.
- **No n8n run history in the cloud.** What happened is visible in the API's audit log and telemetry, and in the
  inbox's email activity.
- **A workflow change means a new image.** It goes through the normal release pipeline, gets tested in CI
  (`automation.yml` end to end) and is released like the other apps.
- **The image is large:** 2.18 GB uncompressed, so a cold start in Azure includes pulling it. The real cold-start
  time on dev is measured and recorded in M6a.md.
- **Internal task-runner mode is deprecated.** Moving to an external runner, as a sidecar container, is a planned
  follow-up when n8n removes internal mode.

## Update 2026-12-07: measured on dev

**The cold start in Azure is 89.8 s** from the post to the first answer, with n8n and the API both at zero.
- **From the system log:**
  - the replica is scheduled after 3 s
  - the image pull takes 14.6 s
  - the container starts at +44 s
  - n8n is ready at about +60 s
  - then the API's own cold start takes about 30 s
- **Warm:** 0.4 s.

**A sender that gives up after 10 s:**
1. **n8n and the API both cold: nothing is stored.** The Container Apps ingress drops the waiting request when the
   client hangs up, so n8n never sees it. The request still woke n8n.
2. **n8n warm, the API cold (the situation at the mail service's retry): stored (201).** n8n finishes the workflow
   after the client hangs up.
3. **The retry itself was answered** 200 after 32.7 s and stored the invoice.

**So the cooldown design holds whatever the mail service's timeout is.** A cold first delivery may be lost, but it
wakes n8n. The retry about 10 minutes later reaches a warm n8n and is stored, so at worst an invoice arrives about
10 minutes late.
- **The API is cold again at that retry:** its default cooldown is 5 minutes. So the retry's answer can still come
  after a short timeout. Any further retry is answered "already there", so this is harmless.
- **The mail service's real timeout** is checked in its logs on prod, once a domain exists.

**Found while verifying: "save no run data" only soft-deletes in n8n 3.4.4.**
- **What happened:** with `EXECUTIONS_DATA_SAVE_ON_SUCCESS/ERROR=none`, n8n marks a finished run as deleted.
  - The run, meaning the whole email with sender, subject and text, stayed in the container with its attachment
    files.
  - A cleanup erases them only once they are 1 hour old (`EXECUTIONS_DATA_HARD_DELETE_BUFFER`), and it runs every
    15 minutes (`EXECUTIONS_DATA_PRUNE_HARD_DELETE_INTERVAL`).
  - Read in the image's code: `findSoftDeletedExecutions`, and `ExecutionPersistence.hardDelete`, which also removes
    binary data.
- **The fix:** buffer `0` and every `1` minute, so the run and its files are gone within about a minute.
  - **Regression test:** `test_n8n_keeps_no_copy_of_an_email`. It failed with 2 runs and 2 files after 150 s, and
    passes with the fix.
- **What remains:** SQLite doesn't overwrite deleted rows, and n8n has no setting for that.
  - Fragments of the header fields (not the attachment) stay in unused database pages until the replica stops.
  - **Verified by hand:** 80 s after an email, 0 runs and 0 files, but the sender, subject and Message-Id were still
    readable in `database.sqlite`.
  - **On Azure that is at most about 15 minutes** after the last email. Only the owner can reach it, through
    `az containerapp exec`.
  - Listed as open point 8 in `docs/legal/README.md`.

