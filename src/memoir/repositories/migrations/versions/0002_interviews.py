"""Single-photograph interviews, ordered turns and source-linked assertions."""

import sqlalchemy as sa
from alembic import op

revision = "0002_interviews"
down_revision = "0001_media_reference"


def upgrade() -> None:
    op.create_table(
        "interview_session",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column(
            "media_id", sa.Uuid(), sa.ForeignKey("media_reference.id"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.Text,
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_table(
        "interview_turn",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column(
            "session_id", sa.Text, sa.ForeignKey("interview_session.id"), nullable=False
        ),
        sa.Column("sequence", sa.Integer, nullable=False),
        sa.Column("user_text", sa.Text, nullable=False),
        sa.Column(
            "submitted_at",
            sa.Text,
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("assistant_text", sa.Text),
        sa.Column("answered_at", sa.Text),
        sa.Column("interviewer", sa.Text),
        sa.Column("extractor", sa.Text),
        sa.UniqueConstraint("session_id", "sequence"),
    )
    op.create_table(
        "interview_assertion",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column(
            "turn_id",
            sa.Text,
            sa.ForeignKey("interview_turn.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("claim", sa.Text, nullable=False),
        sa.Column("origin", sa.Text, nullable=False),
        sa.Column("speaker", sa.Text, nullable=False),
        sa.Column("quote", sa.Text, nullable=False),
        sa.Column("review", sa.Text, nullable=False, server_default="proposed"),
        sa.Column("corrects", sa.Text, sa.ForeignKey("interview_assertion.id")),
    )


def downgrade() -> None:
    op.drop_table("interview_assertion")
    op.drop_table("interview_turn")
    op.drop_table("interview_session")
