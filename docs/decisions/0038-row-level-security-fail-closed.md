# ADR-0038: Row-level security on every organisation's data, failing closed

- **Status:** Accepted (2026-12-11). The owner chose to build it (M9 plan).
- **Date:** 2026-12-11
- **Milestone:** M9a
- **Related:**
  - [ADR-0013](0013-tenancy-org-scoped-routes.md) (tenancy: membership checks, 404 for non-members)
  - [ADR-0021](0021-keyless-runtime-shared-free-tier-database.md) (the app identity owns its database)

## Context

- **Today the API keeps organisations apart in code:**
  - every organisation route depends on `require_membership` (`tenancy.py`)
  - queries filter by `org_id`
  - six tests check it (`test_tenant_isolation.py`)
- **One forgotten filter** in a future query would show another organisation's invoices. Nothing below the code would
  stop it.
- **PostgreSQL row-level security (RLS)** lets the database itself refuse rows. PLAN asks for it "as defence in
  depth".
- **Facts that shape the design** ([PostgreSQL 18, row security](https://www.postgresql.org/docs/18/ddl-rowsecurity.html),
  [`set_config`](https://www.postgresql.org/docs/18/functions-admin.html)):
  - "Superusers and roles with the BYPASSRLS attribute always bypass the row security system."
  - "Table owners normally bypass row security as well," unless the table has `FORCE ROW LEVEL SECURITY`. In Azure
    the app identity owns its tables (it runs the migrations).
  - "If row-level security is enabled for a table, but no applicable policies exist, a default-deny policy is used."
  - "Referential integrity checks … always bypass row security." So the cascades that delete an organisation's rows
    keep working.
  - `set_config(name, value, true)` lasts only for the current transaction. A pooled connection can't carry one
    request's organisations into the next.
- **The tables with an `org_id`:**
  - `documents`, `invoices`, `findings`, `field_reviews`, `audit_events`
  - `inbound_addresses`, `inbound_emails`, `inbound_deliveries`
  - `email_recipients`, `export_links`

  `organizations`, `users` and `memberships` are what the API reads to find a user's organisations, so they stay
  outside RLS.

## Options

| Option | For | Against |
|---|---|---|
| **One app role; each transaction says whom it serves** (`app.scope`, `app.org_ids`) | No new identities or roles; the same code locally, in CI and in Azure; fails closed when the scope is missing | Every process must set its scope, and the "system" scope trusts the process |
| A second database role with `BYPASSRLS` for the worker and the jobs | The database separates the two kinds of process | A second managed identity per environment and new grants; the API still needs per-request organisations |
| No RLS; more tests instead | Simplest | No second lock (the owner chose RLS) |

## Decision

1. **The rule** (migration `rls`), on the ten tables, enabled and **forced**:

   ```sql
   CREATE FUNCTION app_may_see(org uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
     SELECT current_setting('app.scope', true) = 'system'
         OR org = ANY (string_to_array(nullif(current_setting('app.org_ids', true), ''), ',')::uuid[])
   $$;
   CREATE POLICY org_isolation ON <table> USING (app_may_see(org_id)) WITH CHECK (app_may_see(org_id));
   ```

   - **`audit_events`** may also take rows without an organisation (`user.created`, `user.deleted`, …) from a user's
     request. Only the system scope sees them.
2. **Who sets what:**
   - **The API, per request:** after the sign-in, `current_user` sets the user's member organisations.
     - A new personal organisation is added at once.
     - The scope is applied in every transaction of the session (SQLAlchemy `after_begin`).
   - **The token and key routes** (`/public/*`, `/automation/*`) use a system-scoped session. The token or the key is
     their authorisation.
   - **The worker, the sweep, the email jobs, the migrations** (Alembic) and the owner's pilot report run as
     `system`.
   - **Nothing set means nothing seen,** and nothing can be written.
3. **Tests run as the owner, like Azure:**
   - a non-superuser role runs the migrations and owns the tables, so `FORCE` is what keeps it honest
   - the whole API suite runs as that role
   - `test_rls.py` checks:
     - no scope sees nothing
     - an organisation's scope sees only its own rows and can't write into another's
     - the scope doesn't survive into the next transaction on the same connection
     - every table with an `org_id` has forced RLS

## Consequences

- **A forgotten `org_id` filter now returns nothing instead of another organisation's data.** A route that forgets
  its scope fails loudly in the tests.
- **A new table with an `org_id` needs the policy.** A test fails until it has one.
- **Local Docker Compose** connects as a superuser, so RLS doesn't apply there. CI and Azure enforce it.
- **The system scope is a trust decision.** It is set only in the worker, the jobs, the migrations, the report, and
  the token and key routes, each listed above.
- **Cost:** one `set_config` per transaction (negligible). No new Azure resources.
