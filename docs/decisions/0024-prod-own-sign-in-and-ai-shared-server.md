# ADR-0024: Prod gets its own sign-in tenant and AI account; it shares the database server and registry

- **Status:** Proposed (2026-11-29)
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
- **Prod's apps run in Germany West Central** (added 2026-11-29, after the first prod release failed):
  - **Found:** this subscription may have **one Container Apps environment per region**. Azure refused prod's with
    `MaxNumberOfRegionalEnvironmentsInSubExceeded`, and the usage API showed 1 of 1 in North Europe (dev's) and
    0 of 1 in the other EU regions checked.
  - **Tried:** an automatic quota increase to 2 (the documented self-service path,
    [Container Apps quotas](https://learn.microsoft.com/en-us/azure/container-apps/quotas)). It was refused with
    `ContactSupport`, and a support ticket has no stated time.
  - **Options weighed with the owner:**
    - wait for a ticket
    - move dev out of North Europe instead
    - share dev's environment (weaker isolation)
    - run prod's apps in another region
  - **Chosen:** the last option, with Germany West Central.
    - The database, prod's storage and its logs stay in North Europe.
    - Each database round trip gets about 27 ms longer (median North Europe ↔ Germany West Central,
      [Azure network latency](https://learn.microsoft.com/en-us/azure/networking/azure-network-latency)).
    - That's acceptable for a demo and early pilot users.
  - **Reversible:** if the quota is raised later, `apps_location` goes back to empty and prod's apps are
    recreated next to the data, with a new address.

## Consequences

- Real users in M5 sign in to a directory that holds no test accounts, and through a separate AI rate limit.
- Two sign-in tenants and two AI accounts to look after. Both are scripted or in Terraform, and both cost nothing
  while idle.
- The tenants are outside Terraform. The scripts are the record, and running them again shows drift.
- A prod release can't push anything: a compromised prod pipeline can't change the images dev tested.
- Prod's requests are slower than dev's by the database round trips (about 27 ms each). Traffic between EU
  regions is billed per GB, at cents for this app's volume.
- Cost: no new fixed cost ([COSTS.md](../COSTS.md)).

## Sources

- External ID pricing: https://learn.microsoft.com/en-us/entra/external-id/external-identities-pricing
- CIAM tenant creation (ARM): https://learn.microsoft.com/en-us/rest/api/activedirectory/ciam-tenants/create?view=rest-activedirectory-2023-05-17-preview
- User flows in Microsoft Graph: https://learn.microsoft.com/en-us/graph/api/identitycontainer-post-authenticationeventsflows
- Container Apps quotas and quota requests: https://learn.microsoft.com/en-us/azure/container-apps/quotas
- Azure network round-trip latency: https://learn.microsoft.com/en-us/azure/networking/azure-network-latency
- Reusable workflows and environment secrets: https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows
