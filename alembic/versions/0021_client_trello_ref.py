"""client trello link

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-13

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("clients", sa.Column("trello_ref", sa.String(128), nullable=True))


def downgrade() -> None:
    op.drop_column("clients", "trello_ref")
