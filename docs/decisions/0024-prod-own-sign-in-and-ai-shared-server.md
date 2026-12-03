# ADR-0024: Prod gets its own sign-in tenant and AI account; it shares the database server and registry

- **Status:** Accepted (2026-12-03: built and deployed; the fallback was not needed)
- **Date:** 2026-11-29
- **Milestone:** M4b

## Context

M4b adds the second environment, prod: the address shown to employers now and to pilot users from M5. For each
part, prod can either share dev's resource or get its own. Sharing is simpler and sometimes free. Separating
keeps test data and test accounts away from real users, and stops dev work from slowing prod down.

Already decided:
- **Database:** one shared server, one database and one identity per environment
  ([ADR-0021](0021-keyless-runtime-shared-free-tier-database.md)). The free offer covers one server.
- **Release:** the same image digests as dev, after the owner's approval
  ([ADR-0022](0022-release-pipeline-build-once-deploy-dev.md)).

Open: sign-in, AI reading, the registry rights, and how the pipeline runs two environments.

## Options

**Sign-in (Entra External ID):**
1. **Share dev's tenant**, with prod's address as one more redirect URI. Nothing new to create. But test accounts
   and real pilot users would sit in one directory, and dev's settings (`localhost` redirect) would apply to prod.
2. **Own tenant for prod.** A clean user directory, and prod accepts sign-ins only for its own address. One more
   tenant to manage. Free for the first 50,000 monthly active users
   ([pricing](https://learn.microsoft.com/en-us/entra/external-id/external-identities-pricing)).

**AI reading (Azure OpenAI):**
1. **Share dev's account** (M2b). Nothing new. But dev, the live evaluation and prod share one rate limit, dev's
   identities can call the account that prod's documents go through, and the logs are mixed.
2. **Own account for prod.** Its own rate limit (100 of the subscription's 200 thousand tokens per minute for this
   model in the region, checked 2026-11-27), and only prod's app identity may call it. Pay per use, so no fixed cost.

**Registry:** prod's pipeline could push images, or only deploy what dev's pipeline pushed.

**Pipeline:** copy the deploy job for prod, or one reusable workflow that both environments call.

## Decision

- **Sign-in: option 2, an own tenant.**
  - Display name "Belegfluss", domain `belegflussapp.onmicrosoft.com` (`belegfluss` was taken), geography Europe,
    country Germany: the same settings the portal chose for dev.
  - **Created by script, not by hand:** `scripts/azure/entra-tenant.ps1` makes one ARM call
    ([CIAM tenants, Create](https://learn.microsoft.com/en-us/rest/api/activedirectory/ciam-tenants/create?view=rest-activedirectory-2023-05-17-preview));
    azurerm has no resource for this type. `scripts/azure/entra-signin.ps1` registers the two apps, grants admin
    consent and creates the user flow through Microsoft Graph
    ([authenticationEventsFlows](https://learn.microsoft.com/en-us/graph/api/identitycontainer-post-authenticationeventsflows)).
    Both are idempotent and print only public IDs. Dev's tenant stays as it was made in M1.
  - Prod's web app has **no `localhost` redirect**, only prod's own address.
- **AI reading: option 2, an own account,** in the environment stack (`infra/environment/ai.tf`, `create_openai`).
  - Same model, version, Data Zone and content filter as dev, so the M3 evaluation applies.
  - Keys off; only prod's app identity has the OpenAI User role. The pipeline may grant it only because the role and
    the identity are both on its allowed list (the condition in `infra/shared`).
  - dev keeps its M2b account, managed in `infra/shared/ai-dev.tf`.
- **Registry: shared, and only dev's pipeline may push.** Prod's deploy identity has no push right; prod's app
  identity may pull.
- **Pipeline: one reusable workflow** (`deploy-environment.yml`), called for dev and then for prod with the same
  digests. Each environment has its own lock, so a prod release waiting for approval doesn't hold up dev.
- **Prod needs a second Container Apps environment, and the subscription allows one** (added 2026-11-29, after the
  first prod release failed):
  - **Found, step 1:** Azure refused prod's environment in North Europe with
    `MaxNumberOfRegionalEnvironmentsInSubExceeded`. The usage API showed 1 of 1 there (dev's) and 0 of 1 in the
    other EU regions checked.
  - **Tried:** an automatic quota increase to 2, the documented self-service path
    ([Container Apps quotas](https://learn.microsoft.com/en-us/azure/container-apps/quotas)). It was refused with
    `ContactSupport`.
  - **Then tried Germany West Central** for prod's apps, with data staying in North Europe, about 27 ms away
    ([Azure network latency](https://learn.microsoft.com/en-us/azure/networking/azure-network-latency)).
  - **Found, step 2:** `MaxNumberOfGlobalEnvironmentsInSubExceeded`, "cannot have more than 1 Container App
    Environments". The limit is for the whole subscription. It isn't shown in the usage or quota APIs, which only
    list per-region items. Checking per-region numbers only was a mistake.
  - **Options weighed with the owner:**
    - a support ticket for a second environment
    - prod's apps inside dev's environment (shared internal network and log workspace)
    - only one Azure environment
  - **Decided:**
    - The owner files the free quota ticket (2 environments, North Europe).
    - The design stays as planned, with prod's apps next to its data in North Europe. The Germany West Central change
      was reverted.
    - Until the quota is raised, dev is the live demo.
    - If the ticket is refused, the shared environment is the fallback, and this ADR gets a new decision.
  - **Outcome (2026-12-03):** the quota was raised to 20 environments, and prod deployed as designed.
## Consequences

- Real users in M5 sign in to a directory that holds no test accounts, and through a separate AI rate limit.
- Two sign-in tenants and two AI accounts to look after. Both are scripted or in Terraform, and both cost nothing
  while idle.
- The tenants are outside Terraform. The scripts are the record, and running them again shows drift.
- A prod release can't push anything: a compromised prod pipeline can't change the images dev tested.
- Prod depends on a Microsoft decision about the subscription's quota. Until then, prod's storage, logs and AI
  account exist idle at no fixed cost, and the release stops at prod.
- Cost: no new fixed cost ([COSTS.md](../COSTS.md)).

## Sources

- External ID pricing: https://learn.microsoft.com/en-us/entra/external-id/external-identities-pricing
- CIAM tenant creation (ARM): https://learn.microsoft.com/en-us/rest/api/activedirectory/ciam-tenants/create?view=rest-activedirectory-2023-05-17-preview
- User flows in Microsoft Graph: https://learn.microsoft.com/en-us/graph/api/identitycontainer-post-authenticationeventsflows
- Container Apps quotas and quota requests: https://learn.microsoft.com/en-us/azure/container-apps/quotas
- Azure network round-trip latency: https://learn.microsoft.com/en-us/azure/networking/azure-network-latency
- Subscription limits and free quota requests: https://learn.microsoft.com/azure/azure-resource-manager/management/azure-subscription-service-limits
- Reusable workflows and environment secrets: https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows
