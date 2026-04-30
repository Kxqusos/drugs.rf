"""Create search schema."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_create_search_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(sa.text("CREATE SCHEMA IF NOT EXISTS search"))
    op.create_table(
        "medicines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("normalized_name", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("dosage", sa.Text(), nullable=True),
        sa.Column("form", sa.Text(), nullable=True),
        sa.Column("manufacturer", sa.Text(), nullable=True),
        schema="search",
    )
    op.create_index("idx_search_medicines_normalized_name", "medicines", ["normalized_name"], schema="search")
    op.create_table(
        "pharmacies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("lon", sa.Numeric(9, 6), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("working_hours", sa.Text(), nullable=True),
        schema="search",
    )
    op.create_index("idx_search_pharmacies_address", "pharmacies", ["address"], schema="search")
    op.create_table(
        "offers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("medicine_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("search.medicines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pharmacy_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("search.pharmacies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("availability", sa.Text(), nullable=False),
        sa.Column("price_kopeks", sa.Integer(), nullable=False),
        sa.Column("currency", sa.Text(), nullable=False, server_default="RUB"),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("source_offer_id", sa.Text(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        schema="search",
    )
    op.create_index("idx_search_offers_source_offer", "offers", ["source", "source_offer_id"], schema="search")
    op.create_table(
        "source_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        schema="search",
    )


def downgrade() -> None:
    op.drop_table("source_observations", schema="search")
    op.drop_index("idx_search_offers_source_offer", table_name="offers", schema="search")
    op.drop_table("offers", schema="search")
    op.drop_index("idx_search_pharmacies_address", table_name="pharmacies", schema="search")
    op.drop_table("pharmacies", schema="search")
    op.drop_index("idx_search_medicines_normalized_name", table_name="medicines", schema="search")
    op.drop_table("medicines", schema="search")
    op.execute(sa.text("DROP SCHEMA IF EXISTS search"))
