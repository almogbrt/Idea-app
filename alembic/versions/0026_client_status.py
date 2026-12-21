"""client status and engagement type for the client file

Additive only: two new columns on `clients`. Every existing client becomes
"active"; engagement starts empty.

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-21

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "clients",
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
    )
    op.add_column("clients", sa.Column("engagement", sa.String(16), nullable=True))


def downgrade() -> None:
    op.drop_column("clients", "engagement")
    op.drop_column("clients", "status")
