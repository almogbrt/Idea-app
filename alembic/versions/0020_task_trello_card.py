"""task trello card link

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-12

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("trello_card_id", sa.String(64), nullable=True))
    op.create_index(
        "uq_tasks_user_trello_card", "tasks", ["user_id", "trello_card_id"], unique=True
    )


def downgrade() -> None:
    op.drop_index("uq_tasks_user_trello_card", table_name="tasks")
    op.drop_column("tasks", "trello_card_id")
