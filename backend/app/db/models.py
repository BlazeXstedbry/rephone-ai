"""SQLAlchemy ORM schema for RePhone AI (SQLite + PostgreSQL compatible)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DatasetSource(Base):
    __tablename__ = "dataset_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    direct_download_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    license: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(32), nullable=False, default="INR")
    target_column: Mapped[str] = mapped_column(String(120), nullable=False)
    target_semantics: Mapped[str] = mapped_column(Text, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    checksum: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    source_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    records: Mapped[list["DatasetRecord"]] = relationship(back_populates="source", cascade="all, delete-orphan")
    catalog_entries: Mapped[list["PhoneCatalog"]] = relationship(back_populates="source", cascade="all, delete-orphan")
    imports: Mapped[list["DatasetImport"]] = relationship(back_populates="source", cascade="all, delete-orphan")
    training_runs: Mapped[list["TrainingRun"]] = relationship(back_populates="dataset_source")


class DatasetRecord(Base):
    __tablename__ = "dataset_records"
    __table_args__ = (
        UniqueConstraint("source_id", "source_row_id", name="uq_dataset_record_source_row"),
        Index("ix_dataset_records_brand", "brand"),
        Index("ix_dataset_records_model", "model"),
        Index("ix_dataset_records_storage_gb", "storage_gb"),
        Index("ix_dataset_records_age_years", "age_years"),
        Index("ix_dataset_records_condition", "condition"),
        Index("ix_dataset_records_source_id", "source_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("dataset_sources.id", ondelete="CASCADE"), nullable=False)
    source_row_id: Mapped[int] = mapped_column(Integer, nullable=False)
    brand: Mapped[str | None] = mapped_column(String(80), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    launch_price_inr: Mapped[float | None] = mapped_column(Numeric(12, 2, asdecimal=False), nullable=True)
    launch_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    age_years: Mapped[float] = mapped_column(Float, nullable=False)
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    seller_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ram_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    storage_gb: Mapped[float] = mapped_column(Float, nullable=False)
    processor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    display_hz: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery_health_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    camera_mp: Mapped[float | None] = mapped_column(Float, nullable=True)
    condition: Mapped[str | None] = mapped_column(String(48), nullable=True)
    screen_crack: Mapped[str | None] = mapped_column(String(32), nullable=True)
    scratches: Mapped[str | None] = mapped_column(String(48), nullable=True)
    box: Mapped[str | None] = mapped_column(String(32), nullable=True)
    charger: Mapped[str | None] = mapped_column(String(32), nullable=True)
    invoice: Mapped[str | None] = mapped_column(String(32), nullable=True)
    warranty: Mapped[str | None] = mapped_column(String(32), nullable=True)
    network: Mapped[str | None] = mapped_column(String(32), nullable=True)
    repair_history: Mapped[str | None] = mapped_column(String(80), nullable=True)
    estimated_resale_price_inr: Mapped[float] = mapped_column(Numeric(12, 2, asdecimal=False), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    source: Mapped["DatasetSource"] = relationship(back_populates="records")


class PhoneCatalog(Base):
    __tablename__ = "phone_catalog"
    __table_args__ = (
        UniqueConstraint(
            "source_id",
            "normalized_brand",
            "normalized_model",
            "regional_variant",
            "storage_gb",
            "ram_gb",
            name="uq_phone_catalog_variant_v2",
        ),
        Index("ix_phone_catalog_brand_model", "brand", "model"),
        Index("ix_phone_catalog_storage_ram", "storage_gb", "ram_gb"),
        Index("ix_phone_catalog_norm_brand", "normalized_brand"),
        Index("ix_phone_catalog_norm_model", "normalized_model"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    normalized_brand: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    model: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    normalized_model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    regional_variant: Mapped[str] = mapped_column(String(80), nullable=False, default="Global / India")
    storage_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    ram_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    chipset_manufacturer: Mapped[str | None] = mapped_column(String(80), nullable=True)
    chipset_family: Mapped[str | None] = mapped_column(String(80), nullable=True)
    chipset_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    processor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    launch_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    launch_price_inr: Mapped[float | None] = mapped_column(Numeric(12, 2, asdecimal=False), nullable=True)
    display_hz: Mapped[int | None] = mapped_column(Integer, nullable=True)
    camera_mp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    battery_capacity_mah: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    source_id: Mapped[int] = mapped_column(ForeignKey("dataset_sources.id", ondelete="CASCADE"), nullable=False)
    source_record_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(48), nullable=False, default="unverified")
    data_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    is_verified_catalog_entry: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
    catalog_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    source: Mapped["DatasetSource"] = relationship(back_populates="catalog_entries")
    valuations: Mapped[list["ValuationHistory"]] = relationship(back_populates="phone_catalog")
    variants: Mapped[list["PhoneVariant"]] = relationship(back_populates="phone_catalog", cascade="all, delete-orphan")
    enrichment_logs: Mapped[list["SpecificationEnrichmentLog"]] = relationship(
        back_populates="phone_catalog", cascade="all, delete-orphan"
    )
    conflicts: Mapped[list["DataConflict"]] = relationship(back_populates="phone_catalog", cascade="all, delete-orphan")


class ValuationHistory(Base):
    __tablename__ = "valuation_history"
    __table_args__ = (
        Index("ix_valuation_history_created_at", "created_at"),
        Index("ix_valuation_history_brand_model", "brand", "model"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_catalog_id: Mapped[int | None] = mapped_column(
        ForeignKey("phone_catalog.id", ondelete="SET NULL"), nullable=True
    )
    brand: Mapped[str | None] = mapped_column(String(80), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    age_years: Mapped[float] = mapped_column(Float, nullable=False)
    storage_gb: Mapped[float] = mapped_column(Float, nullable=False)
    ram_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    condition: Mapped[str | None] = mapped_column(String(48), nullable=True)
    battery_health_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    asking_price_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    scipy_ols_prediction: Mapped[float] = mapped_column(Float, nullable=False)
    numpy_gd_prediction: Mapped[float] = mapped_column(Float, nullable=False)
    comparison_estimate: Mapped[float] = mapped_column(Float, nullable=False)
    advanced_prediction: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    phone_catalog: Mapped["PhoneCatalog | None"] = relationship(back_populates="valuations")
    feedback_entries: Mapped[list["UserFeedback"]] = relationship(back_populates="valuation", cascade="all, delete-orphan")


class TrainingRun(Base):
    __tablename__ = "training_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dataset_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("dataset_sources.id", ondelete="SET NULL"), nullable=True
    )
    dataset_checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    records_used: Mapped[int] = mapped_column(Integer, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    train_size: Mapped[int] = mapped_column(Integer, nullable=False)
    test_size: Mapped[int] = mapped_column(Integer, nullable=False)
    configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    coefficients: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    convergence_status: Mapped[str | None] = mapped_column(String(120), nullable=True)
    training_duration: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    dataset_source: Mapped["DatasetSource | None"] = relationship(back_populates="training_runs")
    model_versions: Mapped[list["ModelVersion"]] = relationship(back_populates="training_run")


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        Index("ix_model_versions_active", "model_type", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(300), nullable=False)
    dataset_checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    training_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("training_runs.id", ondelete="SET NULL"), nullable=True
    )
    mae: Mapped[float] = mapped_column(Float, nullable=False)
    rmse: Mapped[float] = mapped_column(Float, nullable=False)
    r2: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    training_run: Mapped["TrainingRun | None"] = relationship(back_populates="model_versions")


class DatasetImport(Base):
    __tablename__ = "dataset_imports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("dataset_sources.id", ondelete="SET NULL"), nullable=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    records_received: Mapped[int] = mapped_column(Integer, nullable=False)
    records_valid: Mapped[int] = mapped_column(Integer, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, nullable=False)
    validation_report: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    import_status: Mapped[str] = mapped_column(String(48), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    source: Mapped["DatasetSource | None"] = relationship(back_populates="imports")


class UserFeedback(Base):
    __tablename__ = "user_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    valuation_history_id: Mapped[int] = mapped_column(
        ForeignKey("valuation_history.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feedback_type: Mapped[str] = mapped_column(String(48), nullable=False)
    observed_price_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    valuation: Mapped["ValuationHistory"] = relationship(back_populates="feedback_entries")


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    provider_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    license_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    auth_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class PhoneVariant(Base):
    __tablename__ = "phone_variants"
    __table_args__ = (
        UniqueConstraint(
            "phone_catalog_id",
            "regional_variant",
            "storage_gb",
            "ram_gb",
            name="uq_phone_variants_entry",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_catalog_id: Mapped[int] = mapped_column(
        ForeignKey("phone_catalog.id", ondelete="CASCADE"), nullable=False, index=True
    )
    brand: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    model: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    regional_variant: Mapped[str] = mapped_column(String(80), nullable=False, default="Global / India")
    storage_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    ram_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    chipset_manufacturer: Mapped[str | None] = mapped_column(String(80), nullable=True)
    chipset_family: Mapped[str | None] = mapped_column(String(80), nullable=True)
    chipset_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    battery_capacity_mah: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(48), nullable=False, default="unverified")
    data_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    phone_catalog: Mapped["PhoneCatalog"] = relationship(back_populates="variants")


class SpecificationEnrichmentLog(Base):
    __tablename__ = "specification_enrichment_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_catalog_id: Mapped[int] = mapped_column(
        ForeignKey("phone_catalog.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    original_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    enriched_value: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    verification_status: Mapped[str] = mapped_column(String(48), nullable=False, default="verified")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.9)
    regional_variant: Mapped[str] = mapped_column(String(80), nullable=False, default="Global / India")
    review_status: Mapped[str] = mapped_column(String(48), nullable=False, default="approved")

    phone_catalog: Mapped["PhoneCatalog"] = relationship(back_populates="enrichment_logs")


class DataConflict(Base):
    __tablename__ = "data_conflicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_catalog_id: Mapped[int] = mapped_column(
        ForeignKey("phone_catalog.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    existing_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    incoming_value: Mapped[str] = mapped_column(Text, nullable=False)
    existing_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    incoming_source: Mapped[str] = mapped_column(String(160), nullable=False)
    incoming_source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    existing_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.3)
    incoming_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.9)
    regional_variant: Mapped[str] = mapped_column(String(80), nullable=False, default="Global / India")
    review_status: Mapped[str] = mapped_column(String(48), nullable=False, default="pending_review")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    phone_catalog: Mapped["PhoneCatalog"] = relationship(back_populates="conflicts")


class MarketplaceListing(Base):
    __tablename__ = "marketplace_listings"
    __table_args__ = (
        Index("ix_marketplace_brand_model", "brand", "model"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    marketplace_name: Mapped[str] = mapped_column(String(100), nullable=False)
    brand: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    regional_variant: Mapped[str | None] = mapped_column(String(80), nullable=True)
    storage_gb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ram_gb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    asking_price: Mapped[float] = mapped_column(Numeric(12, 2, asdecimal=False), nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="INR")
    price_label: Mapped[str] = mapped_column(String(64), nullable=False, default="Current asking prices")
    listing_condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str | None] = mapped_column(String(120), nullable=True)
    seller_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    listing_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    listing_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    raw_source_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
