# Setup: Belegfluss on Azure (dev in M4a, prod in M4b)

> How the two environments were created, and how to recreate or remove them. Decisions:
> [ADR-0020](../decisions/0020-terraform-layout-state-and-who-applies.md) (stacks, who applies what),
> [ADR-0021](../decisions/0021-keyless-runtime-shared-free-tier-database.md) (keyless, shared free-tier database,
> region), [ADR-0022](../decisions/0022-release-pipeline-build-once-deploy-dev.md) (release pipeline),
> [ADR-0023](../decisions/0023-public-repository.md) (identifiers masked in public logs).
> **Cost:** about €0.50–2 a month in the first year ([COSTS.md](../COSTS.md)).

## What you need

- **Azure CLI**, signed in as the owner: `az login --tenant <tenant-id>` (MFA,
  [azure-openai-dev.md](azure-openai-dev.md)).
- **GitHub CLI**, signed in: `gh auth login`.
- **Terraform 1.17.2** on `PATH`, official build, SHA-256 checked.
- **Docker**, only for the database role script.

## Order (once)

Every step prints what it does. Steps 2–5 change Azure or GitHub: run them only after reading the plan.

1. **Variable files** (read-only):
   - `scripts/azure/m4-tfvars.ps1` writes `infra/bootstrap/bootstrap.auto.tfvars` and
     `infra/shared/shared.auto.tfvars`.
   - Both are git-ignored and contain identifiers and the budget email, no secrets.
2. **Bootstrap:**
   - `cd infra/bootstrap; terraform init; terraform plan -out bootstrap.tfplan; terraform apply bootstrap.tfplan`
   - Creates the resource groups, the state storage (keys off), and the deploy identity per environment with its
     OIDC trust.
   - State stays local on purpose (see ADR-0020).
3. **Shared:**
   - `cd infra/shared; terraform init -backend-config="storage_account_name=<terraform output -raw tfstate_account in bootstrap>"`
   - then `plan -out shared.tfplan`, `apply shared.tfplan`
   - **Creates** the registry, the PostgreSQL server (Entra only) and the app identities.
   - **Grants** the pipeline's limited rights.
   - **Imports** the M1 budget and the M2b/M3 AI resources.
   - **Then, within 30 minutes: verify the alert email address.**
     - The action group `ag-belegfluss-owner` (M5a) sends the budget address a one-time code: "Verify your email
       for Azure Monitor action group".
     - Open the email's link and enter the code. If the code has expired: Azure portal → Monitor → Alerts →
       Action groups → `ag-belegfluss-owner` → **Resend**.
     - **Without it, no alert email is delivered.** The CLI still shows "Enabled"; only the portal's overview shows
       "Email verification: Pending"
       ([Microsoft](https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/action-groups); found in the [drill](../incidents/2026-12-03-drill-validator-down-on-dev.md)).
     - Check with a test notification (portal: the action group → **Test action group**, email). The email must arrive.
4. **Database roles:** `scripts/azure/db-roles.ps1 -NameSuffix <suffix>`.
   - Creates `belegfluss_dev` and the app identity's role, and revokes `CONNECT` from `PUBLIC`.
   - Opens the firewall for your IP only while it runs.
5. **GitHub environment:** `scripts/azure/github-env.ps1 -NameSuffix <suffix>`.
   - Creates environment `dev` (main only). Azure IDs and resource names become environment **secrets**, only so
     that public logs mask them; sign-in IDs become variables. None is a credential (ADR-0023).
6. **First deploy:** merge to `main` (or run **deploy** manually from `main`). The pipeline then runs, in order:
   - tests, build, scan, push
   - `terraform apply` of `infra/environment`
   - migrations, image updates, smoke test
7. **Sign-in redirect:** add the dev web address (`https://web.<environment domain>`, printed by the pipeline) as a
   **SPA redirect URI** of `belegfluss-web` in the External ID tenant
   ([entra-external-id.md](entra-external-id.md)).

## Prod (M4b)

The same order, for the second environment. `environments` in bootstrap and shared now defaults to `["dev", "prod"]`.

> **Quota first:** a new subscription may allow only **one Container Apps environment in total**, and dev uses it
> (ADR-0024). Belegfluss's request was granted within four days (limit now 20). Ask for 2 environments in North Europe with a free support request of issue type **Service and
> subscription limits (quotas)**. The automatic quota page refused it for this subscription.

1. **Sign-in tenant** (prod has its own, separate from dev's):
   - `scripts/azure/entra-tenant.ps1 -Name <domain prefix> -DisplayName Belegfluss` creates the External ID tenant
     in `rg-belegfluss-identity` (geography Europe, country Germany), like the portal did for dev. It waits until
     the tenant is ready and prints its ID.
   - `scripts/azure/entra-signin.ps1 -TenantId <tenant-id>` registers `belegfluss-api` and `belegfluss-web`,
     grants admin consent and creates the user flow `SignUpSignIn` (email one-time code), as steps 4–6 of
     [entra-external-id.md](entra-external-id.md) do by hand. The CLI gets a Graph token for the new tenant from
     your existing sign-in.
   - Put the printed IDs in `.env.prod` (git-ignored): `BELEGFLUSS_AUTH_*` and `ENTRA_*`, as in `.env`.
2. **Bootstrap, then shared:** plan and apply as in steps 2–3. They add prod's resource group, state container,
   deploy identity (OIDC trust for environment `prod`) and app identity. **Prod's pipeline gets no push right:**
   it deploys the digests that dev's pipeline built.
3. **Database:** `scripts/azure/db-roles.ps1 -NameSuffix <suffix> -Environments prod`.
4. **GitHub environment:** `scripts/azure/github-env.ps1 -Environment prod -NameSuffix <suffix> -Reviewer <your login>`.
   Environment `prod`, usable from `main` only, and **every deployment needs your approval**. There is no AI
   endpoint secret: prod's first deploy creates its own Azure OpenAI account (`infra/environment/ai.tf`).
5. **First prod release:** merge to `main`. dev deploys; then the run waits at `deploy-prod`. In GitHub:
   **Actions** → the run → **Review deployments** → tick `prod` → **Approve and deploy**.
6. **Sign-in redirect:** `scripts/azure/entra-signin.ps1 -TenantId <tenant-id> -RedirectUris https://web.<prod domain>`.
   Prod accepts sign-ins only for its own address (no `localhost`).

## Before real users (M5b)

1. **Impressum details:** run `scripts/azure/impressum.ps1` **in your own terminal**.
   - It asks for your name, postal address (lines separated by `|`) and email.
   - It sets them as secrets of the GitHub environments `dev` and `prod`.
   - The next deploy shows them on `/impressum`. They are public on the website but never in git (ADR-0027).
2. **Sign-in accounts of deleted users:** run `scripts/azure/signin-deletions.ps1` every two weeks
   ([runbook](../runbooks/data-requests.md)).

## Every day

- A merge to `main` deploys to dev, then to prod once you approve the waiting `deploy-prod` job.
- **Infrastructure changes:**
  - `infra/environment`: applied by the pipeline.
  - `infra/shared`, `infra/bootstrap`: applied by you (steps 2–3).
- **Wake-up time:** the first request after a quiet period wakes the app (cold start, numbers in M4a.md).

## Removing everything

Data first (it has `prevent_destroy`), so this needs deliberate steps:
1. Delete the environment resource groups: `az group delete -n rg-belegfluss-dev` (and `rg-belegfluss-prod`).
   This removes the apps, the storage with documents, the logs and prod's Azure OpenAI account.
2. Remove `prevent_destroy` from the database server in `infra/shared/main.tf`, then `terraform destroy` in
   `infra/shared`. This removes the server (both databases), the registry, the identities and the grants.
   It also removes the imported budget and AI resources: remove those from state first (`terraform state rm`) if
   you want to keep them.
3. `terraform destroy` in `infra/bootstrap` (after removing `prevent_destroy` on the state storage).
4. The sign-in tenants: delete their user flows, users and apps, then the tenant, in the Entra admin center
   ([Microsoft Learn](https://learn.microsoft.com/en-us/entra/external-id/customers/how-to-delete-external-tenant-portal)).
