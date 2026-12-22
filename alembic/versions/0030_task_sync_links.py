"""task_sync_links table for signed tasks-sync endpoint.

Revision ID: 0030_task_sync_links
Revises: 0029_marketing_plan_snapshots
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0030_task_sync_links"
down_revision: str | None = "0029_marketing_plan_snapshots"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "task_sync_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idea_os_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("space_task_id", sa.String(length=255), nullable=False),
        sa.Column("trello_card_id", sa.String(length=64), nullable=True),
        sa.Column("last_synced_hash", sa.String(length=64), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_task_sync_links_idea_os_id", "task_sync_links", ["idea_os_id"])
    op.create_index("uq_task_sync_links_space_task_id", "task_sync_links", ["space_task_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_task_sync_links_space_task_id", table_name="task_sync_links")
    op.drop_index("ix_task_sync_links_idea_os_id", table_name="task_sync_links")
    op.drop_table("task_sync_links")
