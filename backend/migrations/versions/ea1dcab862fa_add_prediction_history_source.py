"""add prediction history source

Revision ID: ea1dcab862fa
Revises: ee6d9f69fb1a
Create Date: 2026-12-10 20:55:28.833972

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ea1dcab862fa'
down_revision: Union[str, Sequence[str], None] = 'ee6d9f69fb1a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("predictions", recreate="always") as batch:
        batch.add_column(sa.Column("batch_job_id", sa.Uuid(), nullable=True))
        batch.add_column(
            sa.Column(
                "source",
                sa.String(length=16),
                server_default="single",
                nullable=False,
            )
        )
        batch.create_check_constraint(
            "ck_predictions_source",
            "source IN ('single', 'compare', 'batch')",
        )
        batch.create_check_constraint(
            "ck_predictions_source_batch_link",
            "(source = 'batch' AND batch_job_id IS NOT NULL) OR "
            "(source IN ('single', 'compare') AND batch_job_id IS NULL)",
        )
        batch.create_index(
            "ix_predictions_batch_job",
            ["batch_job_id"],
            unique=False,
        )
        batch.create_foreign_key(
            "fk_predictions_batch_job",
            "batch_jobs",
            ["batch_job_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("predictions", recreate="always") as batch:
        batch.drop_constraint("fk_predictions_batch_job", type_="foreignkey")
        batch.drop_constraint("ck_predictions_source_batch_link", type_="check")
        batch.drop_constraint("ck_predictions_source", type_="check")
        batch.drop_index("ix_predictions_batch_job")
        batch.drop_column("source")
        batch.drop_column("batch_job_id")
