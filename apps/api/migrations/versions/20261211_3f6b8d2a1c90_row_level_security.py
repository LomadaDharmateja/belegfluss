"""row-level security on every organisation's data, failing closed (M9a, ADR-0038)

Revision ID: 3f6b8d2a1c90
Revises: 9e2a6c1f4b70
Create Date: 2026-12-11 10:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "3f6b8d2a1c90"
down_revision: str | None = "9e2a6c1f4b70"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Every table with an org_id, except memberships: the API reads memberships to find out which
# organisations a user may see. A test checks that no table is forgotten (tests/test_rls.py).
TABLES = (
    "documents",
    "invoices",
    "findings",
    "field_reviews",
    "audit_events",
    "inbound_addresses",
    "inbound_emails",
    "inbound_deliveries",
    "email_recipients",
    "export_links",
)

# Unset settings read as NULL (missing_ok), an empty list as no organisation: both see nothing.
MAY_SEE = """
CREATE FUNCTION app_may_see(org uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
    SELECT current_setting('app.scope', true) = 'system'
        OR org = ANY (
            string_to_array(nullif(current_setting('app.org_ids', true), ''), ',')::uuid[]
        )
$$
"""


def upgrade() -> None:
    op.execute(MAY_SEE)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        # The app's role owns the tables (it runs these migrations): without FORCE it would bypass
        # its own policies.
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        if table == "audit_events":
            continue
        op.execute(
            f"CREATE POLICY org_isolation ON {table}"
            " USING (app_may_see(org_id)) WITH CHECK (app_may_see(org_id))"
        )
    # Events about a user rather than an organisation (user.created, user.deleted, ...) are written
    # from the user's own request, so they may be inserted without an organisation; only the system
    # scope reads them back.
    op.execute(
        "CREATE POLICY org_isolation_read ON audit_events FOR SELECT USING (app_may_see(org_id))"
    )
    op.execute(
        "CREATE POLICY org_isolation_insert ON audit_events FOR INSERT"
        " WITH CHECK (org_id IS NULL OR app_may_see(org_id))"
    )
    op.execute(
        "CREATE POLICY org_isolation_delete ON audit_events FOR DELETE USING (app_may_see(org_id))"
    )


def downgrade() -> None:
    for policy in ("org_isolation_read", "org_isolation_insert", "org_isolation_delete"):
        op.execute(f"DROP POLICY {policy} ON audit_events")
    for table in TABLES:
        if table != "audit_events":
            op.execute(f"DROP POLICY org_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP FUNCTION app_may_see(uuid)")
