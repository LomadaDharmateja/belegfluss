"""retention per organisation: delete documents N months after upload (M9b)

Revision ID: 8d1e4b6a2f37
Revises: 3f6b8d2a1c90
Create Date: 2026-12-11 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8d1e4b6a2f37"
down_revision: str | None = "3f6b8d2a1c90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # NULL = off, the default for every organisation (the owner's decision, 2026-12-11).
    op.add_column("organizations", sa.Column("retention_months", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "retention_months_allowed", "organizations", "retention_months IN (3, 6, 12, 24)"
    )


def downgrade() -> None:
    op.drop_constraint("retention_months_allowed", "organizations", type_="check")
    op.drop_column("organizations", "retention_months")
