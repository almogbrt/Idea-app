"""durable replay protection for signed Sites server requests

Revision ID: 0027
Revises: 0026
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("sites_request_nonces",
                    sa.Column("jti", sa.String(36), primary_key=True),
                    sa.Column("expires_at", sa.BigInteger(), nullable=False))
    op.create_index("ix_sites_request_nonces_expires_at", "sites_request_nonces", ["expires_at"])


def downgrade() -> None:
    op.drop_table("sites_request_nonces")
