"""terms, research consent and sign-in deletions (M5b, ADR-0027)

Revision ID: 5b7e2d9c41a3
Revises: bc0a535038c6
Create Date: 2026-12-04 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5b7e2d9c41a3"
down_revision: str | None = "bc0a535038c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GRANT_TO_ADMINS = """
DO $$
BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'azure_pg_admin') THEN
        GRANT SELECT, DELETE ON signin_deletions TO azure_pg_admin;
    END IF;
END $$;
"""


def upgrade() -> None:
    op.add_column("users", sa.Column("terms_version", sa.String(length=20), nullable=True))
    op.add_column(
        "users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users", sa.Column("research_consent_version", sa.String(length=20), nullable=True)
    )
    op.add_column(
        "users", sa.Column("research_consent_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_table(
        "signin_deletions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("idp_tenant_id", sa.String(length=64), nullable=False),
        sa.Column("idp_object_id", sa.String(length=64), nullable=False),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    # The owner's script (scripts/azure/signin-deletions.ps1) signs in as the server's Entra admin,
    # a member of azure_pg_admin, and reads and removes these rows. On Azure that role already holds
    # pg_read_all_data and pg_write_all_data (found in the M5b verification, 2026-12-04), so this
    # grant is redundant there; it stays as a harmless, explicit statement of what the script needs.
    # The role exists only in Azure, not in the local and CI databases.
    op.execute(GRANT_TO_ADMINS)


def downgrade() -> None:
    op.drop_table("signin_deletions")  # drops its grants too
    op.drop_column("users", "research_consent_at")
    op.drop_column("users", "research_consent_version")
    op.drop_column("users", "terms_accepted_at")
    op.drop_column("users", "terms_version")
