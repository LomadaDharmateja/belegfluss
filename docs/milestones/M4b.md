# M4b — Prod live behind an approval, repository public, budget alerts tested

> **Status:** done (2026-12-03). PRs [#14](https://github.com/LomadaDharmateja/belegfluss/pull/14) (public),
> [#15](https://github.com/LomadaDharmateja/belegfluss/pull/15)–[#18](https://github.com/LomadaDharmateja/belegfluss/pull/18)
> (prod and the quota detour); prod deployed on 2026-12-03 after the quota was raised. Decisions:
> [ADR-0023](../decisions/0023-public-repository.md) (public repository),
> [ADR-0024](../decisions/0024-prod-own-sign-in-and-ai-shared-server.md) (prod's own sign-in and AI, shared server).
> Incidents: [quota](../incidents/2026-11-29-prod-release-blocked-by-quota.md),
> [approval by mistake](../incidents/2026-12-03-prod-approved-by-mistake.md). Owner steps:
> [setup/azure-deploy.md](../setup/azure-deploy.md#prod-m4b).

## Like I'm 10

Belegfluss now has two copies in the cloud:
- **A practice copy (dev):** every change lands there first.
- **The real copy (prod):** a change only reaches it when I press "approve".

Each copy has its own login, its own database and its own AI, so a mistake in practice can't touch the real one.
- **Anyone can read the code now:** it was checked first, so no keys or private details are in it.
- **The real copy was stuck for four days:** Microsoft allowed only one copy per account. I asked for more, waited,
  and it was granted.
- **The money alarm was tested:** I made a tiny budget on purpose, and the warning email really arrived.

## Technical

### What prod is

| Part | Prod | Shared with dev? |
|---|---|---|
| Apps and jobs | Own Container Apps environment `cae-belegfluss-prod`: `web`, `api`, `validator` (internal), `worker`, jobs `migrate`, `sweep` | No |
| Sign-in | Own Entra External ID tenant: email one-time code, redirect only to prod's address (no `localhost`) | No |
| AI | Own Azure OpenAI account and deployment (same model, EU Data Zone), keys off | No |
| Data | Database `belegfluss_prod` on the **shared** PostgreSQL server, reachable only by prod's identity; own storage account | Server shared (free tier allows one) |
| Images | The **same digests** dev tested; prod's pipeline has no push right | Registry shared |
| Monitoring | Own Application Insights, 4 alerts, workbook (M5a) | No |
| Identity | `id-belegfluss-app-prod`: pull, queue, blob, AI and telemetry rights on prod's resources only | No |

### How a release reaches prod

`deploy.yml` calls the reusable `deploy-environment.yml` twice with the same digests:
1. dev: apply, migrate, deploy, smoke test.
2. **prod waits for the owner's approval** in the GitHub environment `prod`:
   - `main` only
   - the owner as required reviewer
   - admins can't bypass it (`can_admins_bypass=false`)

   Then it runs the same four steps.

Each environment has its own lock, so a prod release waiting for approval doesn't block dev.

### Results (evidence)

| Check | Result | Evidence |
|---|---|---|
| Prod release | 6 added (apps and jobs), migration succeeded, smoke test passed; the same image digests as dev | deploy run for PR #23, 2026-12-03 10:46–10:50 UTC |
| Prod points only at its own resources | database `belegfluss_prod` as `id-belegfluss-app-prod`; its own AI account, storage, sign-in tenant and Application Insights | `az containerapp show` read-backs, 2026-12-03 |
| Security read-backs | storage: shared keys off, TLS 1.2, no public blobs; validator `external: false`; worker without ingress, queue rule with identity and no secret; Application Insights `DisableLocalAuth = true` | same |
| Least privilege | prod's app identity: AcrPull, plus queue, blob, OpenAI and telemetry rights on prod's resources only | `az role assignment list`, 2026-12-03 |
| From the internet | web 200 (German for a German browser), `/health` 200, `/me` 401 without a token, CORS allows exactly prod's web address | `curl`, 2026-12-03 |
| No drift | `terraform plan`: only the expected rewrite of the worker's queue rule ([ADR-0026](../decisions/0026-terraform-rewrites-worker-queue-rule.md)) | local plan against prod's state, 2026-12-03 |
| First sign-in and walkthrough on prod (owner) | official XML `01.01a-INVOICE_uncefact.xml`: €336.90, "Checked" (one retry while the validator started, about 87 s); synthetic PDF read by prod's own AI account: €447.40, "Please check" | inbox, 2026-12-03 11:03–11:05 UTC |
| Repository public | checked anonymously; private vulnerability reporting on; `main` ruleset: no deletion or force push, PRs only, `gitleaks` required | PROJECT_LOG 2026-11-27 |
| Budget alerts | actual-cost alert (temporary €1 budget) arrived by email; forecast alert from the real €10 budget arrived too | [COSTS.md](../COSTS.md#budget-alerts-tested-m4b-checked-2026-12-02) |
| Measured cost | **€3.08 since 2026-11-01**: €3.07 Azure OpenAI tokens (25 Nov), the rest storage; database, registry, Container Apps and Entra €0 | Cost Management query, 2026-12-03 ([COSTS.md](../COSTS.md#m4b-measured-2026-12-03)) |

### Changes from the plan

- **Four days late, because of a quota.**
  - **What happened:** the subscription allowed one Container Apps environment in total. Moving prod's apps to
    another region (PR #17) failed for the same reason and was reverted (PR #18).
  - **The fix:** a free support request. The limit is now 20.
  - **Details:** [incident](../incidents/2026-11-29-prod-release-blocked-by-quota.md).
- **The sign-in tenant was created by script, not in the portal** (`entra-tenant.ps1`, `entra-signin.ps1`). Prod's
  setup is repeatable and shows drift when run again.
- **Prod was first deployed by an accidental approval, cancelled mid-apply.**
  - **What it left:** a locked state and 5 resources outside it.
  - **Repair:** unlock and import, with the owner's OK. Then a deliberate release.
  - **Details:** [incident](../incidents/2026-12-03-prod-approved-by-mistake.md).
- **No custom domain and no public link yet.** Anyone can sign up on prod, and the privacy policy, Impressum and
  consent come in M5b. The README links prod after that.

### What broke and what I learned

1. **Per-region quota APIs don't show subscription-wide limits.** Test the creation once before recommending a
   workaround.
2. **A called workflow can't have more token rights than its caller** (PR #16). A manual run on the branch caught
   it before the merge.
3. **Windows PowerShell 5.1 adds a byte-order mark when it pipes to native programs.** It broke the first secrets.
   Pass values with `--body`.
4. **A cancelled `terraform apply` leaves its lock, and Azure finishes what it started.** Repair: `force-unlock`
   with the lock's ID, `terraform import` for what Azure finished, then a plan that shows only what's really missing.
5. **One click approves prod.** The approval gate works, but nothing protects against clicking the wrong button.
   The incident lists what could.

### What M4b can and cannot do

- **Can:**
  - prod on Azure, released only with the owner's approval and only with images dev tested
  - separate sign-in, AI, data and monitoring
  - no secret anywhere
  - a public repository with masked run logs
  - budget alerts that are proven to arrive
- **Cannot (yet):**
  - **real users:** M5b first (legal pages, consent, export and delete), then the pilot in M5c
  - **a custom domain:** later
  - **private networking:** M9
  - **a separate database server for prod:** a cost decision, after the free year

## For interviews

**Say it in 6 sentences:**
1. "Belegfluss has a dev and a prod environment on Azure. Prod gets exactly the image digests dev tested, and only
   after my approval in GitHub."
2. "Prod has its own sign-in tenant, AI account, storage, monitoring and identity, and it shares only the free-tier
   database server, with a database only prod's identity can reach."
3. "The first prod release hit an undocumented subscription-wide limit of one Container Apps environment. A region
   change I recommended failed the same way, so I reverted it, wrote it up, and requested the quota."
4. "Later I approved prod by mistake and cancelled mid-apply. I recovered with force-unlock and terraform import,
   verified with a plan, and then released on purpose."
5. "Before making the repository public, I removed run logs that printed Azure identifiers and masked the rest."
6. "Running cost so far is about three euros, almost all of it AI tokens from the evaluation runs."

**Likely questions and good answers:**

- **Why share the database server between dev and prod?**
  - The free tier covers one server, and the databases are separate with separate identities.
  - For real customers I would give prod its own server, and it's written down as a decision for after the free
    year.
- **What happens if a prod release fails halfway?**
  - The run stops; prod keeps the old images, because apps only switch after Terraform and migrations succeed.
  - If Terraform itself is interrupted, the state lock and any resource Azure finished have to be reconciled: unlock,
    import, plan. I did exactly that.
- **How do you stop someone from deploying to prod?**
  - The GitHub environment needs the owner's approval, works only from `main`, and admins can't bypass it.
  - Prod's pipeline identity can't push images.
  - Its role grants are limited by an ABAC condition to its own app identity.
- **What would you add to the approval?** A short checklist in the approval comment, or a wait timer. A second
  reviewer is the real fix, but a solo project has none.

## Claims audit (end of M4b)

Scope: README, PLAN (M4), ADR-0023, ADR-0024, setup guide (prod), COSTS (M4b), incidents, this document.

| # | Claim | Where | Status | Evidence / action |
|---|---|---|---|---|
| 1 | Prod runs on Azure Container Apps in North Europe | README, M4b | ✅ confirmed | `az containerapp env list`, `az containerapp list`, 2026-12-03 |
| 2 | Prod gets the same image digests as dev | M4b, ADR-0022 | ✅ confirmed | digests compared per app, 2026-12-03 |
| 3 | Prod deploys only after the owner's approval; admins can't bypass | M4b, setup | ✅ confirmed | approvals API for the prod runs; `can_admins_bypass=false` (PROJECT_LOG 2026-11-29) |
| 4 | Prod uses its own sign-in, AI, storage, database and monitoring | M4b, ADR-0024 | ✅ confirmed | read-backs of the app settings, 2026-12-03 |
| 5 | No drift on prod | M4b, PLAN acceptance | ⚠️ caveat | one expected change, the worker's queue rule (ADR-0026); nothing else |
| 6 | The prod walkthrough worked (XML checked, PDF read by AI) | M4b | ✅ confirmed | owner signed in; inbox values and traces, 2026-12-03 |
| 7 | The repository is public with no secrets in history | README, ADR-0023 | ✅ confirmed | anonymous check and gitleaks (2026-11-27); every CI run since |
| 8 | Budget alert emails arrive | COSTS, M4b | ✅ confirmed | owner's mailbox, 2026-12-02 |
| 9 | €3.08 spent since 2026-11-01 | COSTS, M4b | ✅ confirmed | Cost Management query, 2026-12-03; today's cost still lags |
| 10 | The quota is now 20 environments | M4b, incident | ✅ confirmed | `Microsoft.App/locations/northeurope/usages`, 2026-12-03 |

## Next

- **M5a:** finish the alert drill and the M5a write-up.
- **M5b:** export and delete per user, Impressum and privacy policy, consent. Then the README links prod.
