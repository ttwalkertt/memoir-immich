"""Establish installation-scoped external media identity."""

import sqlalchemy as sa
from alembic import op

revision = "0001_media_reference"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "media_reference",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("repository_id", sa.Uuid(), nullable=False),
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.UniqueConstraint("repository_id", "asset_id", name="uq_media_source"),
    )


def downgrade() -> None:
    op.drop_table("media_reference")
