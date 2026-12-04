"""add_device_intelligence_tables

Revision ID: f3a1c8e24b90
Revises: e71b671b447f
Create Date: 2026-12-04 08:10:00.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "f3a1c8e24b90"
down_revision = "e71b671b447f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("phone_catalog", schema=None) as batch_op:
        batch_op.add_column(sa.Column("normalized_brand", sa.String(length=80), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("normalized_model", sa.String(length=120), nullable=False, server_default=""))
        batch_op.add_column(
            sa.Column("regional_variant", sa.String(length=80), nullable=False, server_default="Global / India")
        )
        batch_op.add_column(sa.Column("chipset_manufacturer", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("chipset_family", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("chipset_name", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("battery_capacity_mah", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("source_record_id", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("source_url", sa.String(length=500), nullable=True))
        batch_op.add_column(
            sa.Column("verification_status", sa.String(length=48), nullable=False, server_default="unverified")
        )
        batch_op.add_column(sa.Column("data_confidence", sa.Float(), nullable=False, server_default=sa.text("0.5")))
        batch_op.add_column(sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True))

    op.execute(
        "UPDATE phone_catalog "
        "SET normalized_brand = LOWER(TRIM(brand)), "
        "normalized_model = LOWER(TRIM(model))"
    )

    with op.batch_alter_table("phone_catalog", schema=None) as batch_op:
        batch_op.drop_constraint("uq_phone_catalog_variant", type_="unique")
        batch_op.create_unique_constraint(
            "uq_phone_catalog_variant_v2",
            ["source_id", "normalized_brand", "normalized_model", "regional_variant", "storage_gb", "ram_gb"],
        )
        batch_op.create_index("ix_phone_catalog_norm_brand", ["normalized_brand"], unique=False)
        batch_op.create_index("ix_phone_catalog_norm_model", ["normalized_model"], unique=False)

    op.create_table(
        "data_sources",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("provider_type", sa.String(length=64), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("license_reference", sa.String(length=200), nullable=True),
        sa.Column("auth_required", sa.Boolean(), nullable=False),
        sa.Column("rate_limit_rpm", sa.Integer(), nullable=False),
        sa.Column("reliability_score", sa.Float(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_data_sources_name", "data_sources", ["name"], unique=True)

    op.create_table(
        "phone_variants",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("phone_catalog_id", sa.Integer(), nullable=False),
        sa.Column("brand", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("regional_variant", sa.String(length=80), nullable=False),
        sa.Column("storage_gb", sa.Integer(), nullable=False),
        sa.Column("ram_gb", sa.Integer(), nullable=False),
        sa.Column("chipset_manufacturer", sa.String(length=80), nullable=True),
        sa.Column("chipset_family", sa.String(length=80), nullable=True),
        sa.Column("chipset_name", sa.String(length=120), nullable=True),
        sa.Column("battery_capacity_mah", sa.Integer(), nullable=True),
        sa.Column("verification_status", sa.String(length=48), nullable=False),
        sa.Column("data_confidence", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["phone_catalog_id"], ["phone_catalog.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "phone_catalog_id",
            "regional_variant",
            "storage_gb",
            "ram_gb",
            name="uq_phone_variants_entry",
        ),
    )
    op.create_index("ix_phone_variants_brand", "phone_variants", ["brand"], unique=False)
    op.create_index("ix_phone_variants_model", "phone_variants", ["model"], unique=False)
    op.create_index("ix_phone_variants_phone_catalog_id", "phone_variants", ["phone_catalog_id"], unique=False)

    op.create_table(
        "specification_enrichment_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("phone_catalog_id", sa.Integer(), nullable=False),
        sa.Column("field_name", sa.String(length=80), nullable=False),
        sa.Column("original_value", sa.Text(), nullable=True),
        sa.Column("enriched_value", sa.Text(), nullable=False),
        sa.Column("source_name", sa.String(length=160), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verification_status", sa.String(length=48), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("regional_variant", sa.String(length=80), nullable=False),
        sa.Column("review_status", sa.String(length=48), nullable=False),
        sa.ForeignKeyConstraint(["phone_catalog_id"], ["phone_catalog.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_specification_enrichment_logs_field_name", "specification_enrichment_logs", ["field_name"], unique=False)
    op.create_index("ix_specification_enrichment_logs_phone_catalog_id", "specification_enrichment_logs", ["phone_catalog_id"], unique=False)

    op.create_table(
        "data_conflicts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("phone_catalog_id", sa.Integer(), nullable=False),
        sa.Column("field_name", sa.String(length=80), nullable=False),
        sa.Column("existing_value", sa.Text(), nullable=True),
        sa.Column("incoming_value", sa.Text(), nullable=False),
        sa.Column("existing_source", sa.String(length=160), nullable=True),
        sa.Column("incoming_source", sa.String(length=160), nullable=False),
        sa.Column("incoming_source_url", sa.String(length=500), nullable=True),
        sa.Column("existing_confidence", sa.Float(), nullable=False),
        sa.Column("incoming_confidence", sa.Float(), nullable=False),
        sa.Column("regional_variant", sa.String(length=80), nullable=False),
        sa.Column("review_status", sa.String(length=48), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["phone_catalog_id"], ["phone_catalog.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_data_conflicts_field_name", "data_conflicts", ["field_name"], unique=False)
    op.create_index("ix_data_conflicts_phone_catalog_id", "data_conflicts", ["phone_catalog_id"], unique=False)

    op.create_table(
        "marketplace_listings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("marketplace_name", sa.String(length=100), nullable=False),
        sa.Column("brand", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("regional_variant", sa.String(length=80), nullable=True),
        sa.Column("storage_gb", sa.Integer(), nullable=True),
        sa.Column("ram_gb", sa.Integer(), nullable=True),
        sa.Column("asking_price", sa.Numeric(precision=12, scale=2, asdecimal=False), nullable=False),
        sa.Column("currency", sa.String(length=16), nullable=False),
        sa.Column("price_label", sa.String(length=64), nullable=False),
        sa.Column("listing_condition", sa.String(length=64), nullable=True),
        sa.Column("location", sa.String(length=120), nullable=True),
        sa.Column("seller_type", sa.String(length=64), nullable=True),
        sa.Column("listing_url", sa.String(length=600), nullable=True),
        sa.Column("listing_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column("raw_source_id", sa.String(length=160), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_marketplace_brand_model", "marketplace_listings", ["brand", "model"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_marketplace_brand_model", table_name="marketplace_listings")
    op.drop_table("marketplace_listings")
    op.drop_index("ix_data_conflicts_phone_catalog_id", table_name="data_conflicts")
    op.drop_index("ix_data_conflicts_field_name", table_name="data_conflicts")
    op.drop_table("data_conflicts")
    op.drop_index("ix_specification_enrichment_logs_phone_catalog_id", table_name="specification_enrichment_logs")
    op.drop_index("ix_specification_enrichment_logs_field_name", table_name="specification_enrichment_logs")
    op.drop_table("specification_enrichment_logs")
    op.drop_index("ix_phone_variants_phone_catalog_id", table_name="phone_variants")
    op.drop_index("ix_phone_variants_model", table_name="phone_variants")
    op.drop_index("ix_phone_variants_brand", table_name="phone_variants")
    op.drop_table("phone_variants")
    op.drop_index("ix_data_sources_name", table_name="data_sources")
    op.drop_table("data_sources")

    with op.batch_alter_table("phone_catalog", schema=None) as batch_op:
        batch_op.drop_index("ix_phone_catalog_norm_model")
        batch_op.drop_index("ix_phone_catalog_norm_brand")
        batch_op.drop_constraint("uq_phone_catalog_variant_v2", type_="unique")
        batch_op.create_unique_constraint(
            "uq_phone_catalog_variant", ["source_id", "brand", "model", "storage_gb", "ram_gb"]
        )
        batch_op.drop_column("last_verified_at")
        batch_op.drop_column("data_confidence")
        batch_op.drop_column("verification_status")
        batch_op.drop_column("source_url")
        batch_op.drop_column("source_record_id")
        batch_op.drop_column("battery_capacity_mah")
        batch_op.drop_column("chipset_name")
        batch_op.drop_column("chipset_family")
        batch_op.drop_column("chipset_manufacturer")
        batch_op.drop_column("regional_variant")
        batch_op.drop_column("normalized_model")
        batch_op.drop_column("normalized_brand")
