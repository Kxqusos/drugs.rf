"""Create analytics schema."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_create_analytics_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(sa.text("CREATE SCHEMA IF NOT EXISTS analytics"))
    op.create_table(
        "search_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("normalized_query", sa.Text(), nullable=False),
        sa.Column("coarse_location_bucket", sa.Text(), nullable=False),
        sa.Column("result_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="analytics",
    )
    op.create_index("idx_analytics_search_events_created_at", "search_events", ["created_at"], schema="analytics")
    op.create_table(
        "frequent_queries_daily",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("normalized_query", sa.Text(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="analytics",
    )
    op.create_index(
        "idx_analytics_frequent_queries_daily_unique",
        "frequent_queries_daily",
        ["day", "normalized_query"],
        schema="analytics",
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("idx_analytics_frequent_queries_daily_unique", table_name="frequent_queries_daily", schema="analytics")
    op.drop_table("frequent_queries_daily", schema="analytics")
    op.drop_index("idx_analytics_search_events_created_at", table_name="search_events", schema="analytics")
    op.drop_table("search_events", schema="analytics")
    op.execute(sa.text("DROP SCHEMA IF EXISTS analytics"))
