"""Append-only author review of extracted assertions."""

import sqlalchemy as sa
from alembic import op

revision = "0003_assertion_reviews"
down_revision = "0002_interviews"


def upgrade() -> None:
    op.create_table(
        "assertion_review",
        sa.Column("request_id", sa.Text, primary_key=True),
        sa.Column(
            "assertion_id",
            sa.Text,
            sa.ForeignKey("interview_assertion.id"),
            nullable=False,
        ),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("decision", sa.Text, nullable=False),
        sa.Column("correction", sa.Text),
        sa.Column(
            "reviewed_at",
            sa.Text,
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("assertion_id", "revision"),
        sa.CheckConstraint("revision > 0"),
        sa.CheckConstraint("""(decision = 'correct' AND correction IS NOT NULL AND length(trim(correction)) > 0)
                            OR (decision IN ('confirm','reject') AND correction IS NULL)"""),
    )


def downgrade() -> None:
    op.drop_table("assertion_review")
