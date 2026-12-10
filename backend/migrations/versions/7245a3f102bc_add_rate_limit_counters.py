"""add atomic API rate-limit counters

Revision ID: 7245a3f102bc
Revises: ea1dcab862fa
Create Date: 2026-12-10 23:29:31

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7245a3f102bc"
down_revision: Union[str, Sequence[str], None] = "ea1dcab862fa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create shared fixed-window rate-limit counters."""
    op.create_table(
        "rate_limit_counters",
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("identifier_hash", sa.String(length=64), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "scope IN ('ip', 'api_key', 'api_key_score', 'api_key_batch')",
            name="ck_rate_limit_counters_scope",
        ),
        sa.CheckConstraint(
            "request_count >= 0",
            name="ck_rate_limit_counters_count_nonnegative",
        ),
        sa.PrimaryKeyConstraint("scope", "identifier_hash"),
    )
    op.create_index(
        "ix_rate_limit_counters_window",
        "rate_limit_counters",
        ["window_start"],
        unique=False,
    )


def downgrade() -> None:
    """Drop shared fixed-window rate-limit counters."""
    op.drop_index("ix_rate_limit_counters_window", table_name="rate_limit_counters")
    op.drop_table("rate_limit_counters")
