# ADR-0039: The database's public endpoint and the validator's environment-wide reach are accepted until there are paying users

- **Status:** Accepted (2026-12-11). Decided by the owner in the M9 plan, at €0.
- **Date:** 2026-12-11
- **Milestone:** M9a
- **Related:**
  - [ADR-0005](0005-validator-as-internal-daemon.md) (the validator has no authentication)
  - [ADR-0021](0021-keyless-runtime-shared-free-tier-database.md) (keyless runtime, the shared database server)
  - [ADR-0037](0037-aks-torn-down-container-apps-stay.md) (AKS, which isolated the validator, is torn down)

## Context

Two weak spots were carried into M9 (ARCHITECTURE §7, M8):

1. **The PostgreSQL server has a public endpoint.**
   - Its firewall rule "Allow Azure services" (`0.0.0.0`) lets any Azure address try to connect, not only ours.
     Container Apps on the consumption plan have no fixed outbound address that a narrower rule could name.
   - **What stands in the way:**
     - Microsoft Entra sign-in only: `password_auth_enabled = false`, so no password exists that could be guessed or
       leaked.
     - TLS is required (`sslmode=require`).
     - Each environment's identity has its own database.
     - Since M9a, row-level security ([ADR-0038](0038-row-level-security-fail-closed.md)).
2. **The validator is reachable from anything inside the Container Apps environment.**
   - It has internal ingress only (never from the internet, checked by the smoke test after every deploy), but no
     authentication.
   - The other apps in the environment are ours: web, api, worker, n8n.
   - Only Kubernetes gave per-app isolation (M8: a NetworkPolicy, tried for real), and AKS is torn down.

**What closing them would take:**
- **The database:** a virtual network for the Container Apps environment and a private endpoint for the server.
  - About €7 a month per private endpoint, every month.
  - A new environment, because an existing environment can't be moved into a virtual network.
- **The validator:** either the same virtual network with network security rules, or a shared secret in front of
  the validator (an extra proxy, because the KoSIT daemon has no authentication of its own).

## Options

| Option | For | Against |
|---|---|---|
| **Accept both, with the protections above, and revisit when there are paying users** | €0; the strong controls (Entra-only, TLS, RLS, internal ingress) already hold | A public database endpoint remains; any app in the environment could call the validator |
| Private networking now | The textbook setup | About €7+ a month ongoing, more than half the project's careful-path budget per year; a new environment and a migration |
| A secret-checking proxy in front of the validator | Closes the second point at €0 | A new component for a risk among our own four apps |

## Decision

1. **Both are accepted** and listed in the ASVS checklist (`docs/security/asvs-l1.md`) as accepted risks.
2. **Revisit when one of these holds:**
   - the first paying user
   - an app in the environment that isn't ours
   - a finding that a database sign-in was attempted from an unknown address (Azure's logs)

## Consequences

- **€0.** Nothing changes in Azure.
- **The checks stay:**
  - the smoke test asserts that the validator has no external ingress
  - the database refuses passwords
  - RLS fails closed
- **M10's launch text** must not claim private networking.
