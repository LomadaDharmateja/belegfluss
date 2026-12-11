# M9 checks against dev in Azure (2026-12-11)

## Row-level security is active (after the M9a release reached dev)

Read-only, as the server's Entra admin (a member of `azure_pg_admin`), through psql in Docker with a temporary
firewall rule (removed afterwards):

| Query | Answer |
|---|---|
| `SELECT version_num FROM alembic_version` | `3f6b8d2a1c90` (the RLS migration) |
| `relforcerowsecurity` of `documents` | `true` |
| The admin role: `rolbypassrls`, `rolsuper` | `false`, `false` |
| `SELECT count(*) FROM documents`, no scope | **0** |
| The same after `SET app.scope = 'system'` | 12 |

Without its own `SET app.scope = 'system'`, the owner's pilot report would now count 0 everywhere. `report.sql`
sets it (ADR-0038).

## Backup and restore drill (`scripts/azure/restore-drill.ps1`)

**Database:** point-in-time restore of the shared server as a temporary new server, then compared and deleted.
- **Restore time:** 8.1 minutes.
- **Restore point:** 2026-12-11 17:11:30 UTC.

| Table (`belegfluss_dev`) | Live at the restore point | Restored copy |
|---|---:|---:|
| organizations | 1 | 1 |
| users | 1 | 1 |
| documents | 12 | 12 |
| invoices | 11 | 11 |
| findings | 19 | 19 |
| audit_events | 52 | 52 |

**Files:** in a separate container (`restore-drill`, never the invoices), a file was written, deleted (listed as
deleted), restored from soft delete in 2.9 s, and compared: the content was equal.
- The owner had a data role on that container only, during the drill.

**What went wrong on the first run:**
- **The role:** a fixed 90-second wait wasn't enough for the new role assignment to apply. The script now retries
  for up to 5 minutes.
- **PowerShell:** 5.1 stopped on `az`'s progress output on stderr. The commands now use `--no-progress
  --only-show-errors`.
- **Cleanup:** the temporary server was deleted on the first run anyway (a `finally` block). Afterwards no drill
  server and no extra data role were left.
