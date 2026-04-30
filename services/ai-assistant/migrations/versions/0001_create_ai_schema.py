"""Create AI assistant schema."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_create_ai_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(sa.text("CREATE SCHEMA IF NOT EXISTS ai"))
    op.create_table(
        "conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="ai",
    )
    op.create_table(
        "messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("safety_refused", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("diagnosis_detected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="ai",
    )
    op.create_index("idx_ai_messages_conversation", "messages", ["conversation_id"], schema="ai")


def downgrade() -> None:
    op.drop_index("idx_ai_messages_conversation", table_name="messages", schema="ai")
    op.drop_table("messages", schema="ai")
    op.drop_table("conversations", schema="ai")
    op.execute(sa.text("DROP SCHEMA IF EXISTS ai"))
