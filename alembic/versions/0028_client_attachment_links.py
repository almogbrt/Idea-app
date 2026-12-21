"""client attachments can link an existing Drive file (web_url)

Additive: a nullable column. Rows with web_url are linked Drive files (for
example Google Sheets, which can't be uploaded as bytes); unlinking them
never deletes the Drive file.

Revision ID: 0028
Revises: 0027
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("client_attachments", sa.Column("web_url", sa.String(1000), nullable=True))


def downgrade() -> None:
    op.drop_column("client_attachments", "web_url")
