"""Transactional, idempotent dataset import service and import-history queries."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import delete, desc, func, select
from sqlalchemy.orm import Session

from app.config import (
    PRIMARY_CLEAN_CSV,
    PRIMARY_DATASET_REPO,
    PRIMARY_DATASET_URL,
    PRIMARY_RAW_CSV,
    QUALITY_REPORT_PATH,
)
from app.db.models import DatasetImport, DatasetRecord, DatasetSource, PhoneCatalog
from app.db.session import SessionLocal, init_db
from app.ml.data_loader import PRIMARY_INR_ADAPTER, compute_sha256, load_primary_dataset
from app.ml.model_registry import atomic_write_json
from app.ml.validation import validate_and_clean_dataframe
from app.services.dataset_download import download_csv_atomic


def _mode_or_none(series: pd.Series) -> str | None:
    s = series.dropna().astype(str)
    if s.empty:
        return None
    m = s.mode()
    return str(m.iloc[0]) if not m.empty else str(s.iloc[0])


def _int_median_or_none(series: pd.Series) -> int | None:
    s = pd.to_numeric(series, errors="coerce").dropna()
    return int(round(float(s.median()))) if not s.empty else None


def _float_median_or_none(series: pd.Series) -> float | None:
    s = pd.to_numeric(series, errors="coerce").dropna()
    return round(float(s.median()), 2) if not s.empty else None


def rebuild_phone_catalog_for_source(db: Session, source: DatasetSource, df: pd.DataFrame) -> int:
    """Group valid dataset records by (brand, model, storage_gb, ram_gb) into phone_catalog."""
    if not {"brand", "model", "storage_gb", "ram_gb"}.issubset(df.columns):
        return 0

    db.execute(delete(PhoneCatalog).where(PhoneCatalog.source_id == source.id))
    grouped = df.groupby(["brand", "model", "storage_gb", "ram_gb"], dropna=True)
    catalog_rows: list[PhoneCatalog] = []

    for (brand, model, storage_gb, ram_gb), grp in grouped:
        avg_resale = round(float(grp["estimated_resale_price_inr"].mean()), 2)
        min_age = float(grp["age_years"].min())
        max_age = float(grp["age_years"].max())
        conditions = sorted(grp["condition"].dropna().astype(str).unique().tolist()) if "condition" in grp.columns else []

        catalog_rows.append(
            PhoneCatalog(
                brand=str(brand),
                normalized_brand=str(brand).strip().lower(),
                model=str(model),
                normalized_model=str(model).strip().lower(),
                regional_variant="Global / India",
                storage_gb=int(storage_gb),
                ram_gb=int(ram_gb),
                processor=_mode_or_none(grp["processor"]) if "processor" in grp.columns else None,
                launch_year=_int_median_or_none(grp["launch_year"]) if "launch_year" in grp.columns else None,
                launch_price_inr=_float_median_or_none(grp["launch_price_inr"]) if "launch_price_inr" in grp.columns else None,
                display_hz=_int_median_or_none(grp["display_hz"]) if "display_hz" in grp.columns else None,
                camera_mp=_int_median_or_none(grp["camera_mp"]) if "camera_mp" in grp.columns else None,
                sample_count=int(len(grp)),
                source_id=source.id,
                verification_status="unverified",
                data_confidence=0.35,
                is_verified_catalog_entry=False,
                is_synthetic=bool(source.is_synthetic),
                catalog_metadata={
                    "avg_resale_price_inr": avg_resale,
                    "age_range_years": [min_age, max_age],
                    "observed_conditions": conditions,
                    "catalog_type": "dataset_derived_synthetic_catalogue",
                    "disclosure": (
                        "Dataset-derived catalogue from synthetic educational records; not a verified retail SKU database."
                    ),
                },
            )
        )

    db.add_all(catalog_rows)
    return len(catalog_rows)


def import_primary_dataset(db: Session | None = None) -> dict[str, Any]:
    """Idempotently import phones_primary.csv into SQLite/PostgreSQL."""
    init_db()
    if not PRIMARY_RAW_CSV.is_file():
        download_csv_atomic(force=False)

    checksum = compute_sha256(PRIMARY_RAW_CSV)
    raw_df = load_primary_dataset(PRIMARY_RAW_CSV)
    validation = validate_and_clean_dataframe(raw_df, save_cleaned_path=PRIMARY_CLEAN_CSV)
    if not validation.is_valid:
        raise RuntimeError(f"Primary dataset validation failed: {validation.errors}")
    atomic_write_json(QUALITY_REPORT_PATH, validation.report)

    clean_df = validation.cleaned_df
    owns_session = db is None
    session = db if db is not None else SessionLocal()

    try:
        existing_source = session.scalar(
            select(DatasetSource).where(DatasetSource.checksum == checksum)
        )
        if existing_source is not None:
            existing_record_count = session.scalar(
                select(func.count(DatasetRecord.id)).where(DatasetRecord.source_id == existing_source.id)
            ) or 0
            existing_catalog_count = session.scalar(
                select(func.count(PhoneCatalog.id)).where(PhoneCatalog.source_id == existing_source.id)
            ) or 0
            if existing_record_count == len(clean_df) and existing_catalog_count > 0:
                return {
                    "status": "already_imported_idempotent",
                    "source_id": existing_source.id,
                    "checksum": checksum,
                    "records_in_db": int(existing_record_count),
                    "catalog_entries_in_db": int(existing_catalog_count),
                }
            source = existing_source
            session.execute(delete(DatasetRecord).where(DatasetRecord.source_id == source.id))
        else:
            source = DatasetSource(
                name=PRIMARY_INR_ADAPTER.source_name,
                source_url=PRIMARY_DATASET_REPO,
                direct_download_url=PRIMARY_DATASET_URL,
                license=PRIMARY_INR_ADAPTER.license_name,
                currency=PRIMARY_INR_ADAPTER.currency,
                target_column=PRIMARY_INR_ADAPTER.target_column,
                target_semantics=PRIMARY_INR_ADAPTER.target_semantics,
                is_synthetic=PRIMARY_INR_ADAPTER.is_synthetic,
                checksum=checksum,
                source_notes=(
                    "Primary Apache-2.0 synthetic educational Indian smartphone dataset. "
                    "External normalized_used_price benchmark intentionally kept unmerged."
                ),
            )
            session.add(source)
            session.flush()

        records_payload = []
        for idx, row in clean_df.iterrows():
            records_payload.append(
                {
                    "source_id": source.id,
                    "source_row_id": int(idx) + 1,
                    "brand": str(row["brand"]) if pd.notna(row.get("brand")) else None,
                    "model": str(row["model"]) if pd.notna(row.get("model")) else None,
                    "launch_price_inr": float(row["launch_price_inr"]) if pd.notna(row.get("launch_price_inr")) else None,
                    "launch_year": int(row["launch_year"]) if pd.notna(row.get("launch_year")) else None,
                    "age_years": float(row["age_years"]),
                    "city": str(row["city"]) if pd.notna(row.get("city")) else None,
                    "seller_type": str(row["seller_type"]) if pd.notna(row.get("seller_type")) else None,
                    "ram_gb": float(row["ram_gb"]) if pd.notna(row.get("ram_gb")) else None,
                    "storage_gb": float(row["storage_gb"]),
                    "processor": str(row["processor"]) if pd.notna(row.get("processor")) else None,
                    "display_hz": float(row["display_hz"]) if pd.notna(row.get("display_hz")) else None,
                    "battery_health_pct": float(row["battery_health_pct"]) if pd.notna(row.get("battery_health_pct")) else None,
                    "camera_mp": float(row["camera_mp"]) if pd.notna(row.get("camera_mp")) else None,
                    "condition": str(row["condition"]) if pd.notna(row.get("condition")) else None,
                    "screen_crack": str(row["screen_crack"]) if pd.notna(row.get("screen_crack")) else None,
                    "scratches": str(row["scratches"]) if pd.notna(row.get("scratches")) else None,
                    "box": str(row["box"]) if pd.notna(row.get("box")) else None,
                    "charger": str(row["charger"]) if pd.notna(row.get("charger")) else None,
                    "invoice": str(row["invoice"]) if pd.notna(row.get("invoice")) else None,
                    "warranty": str(row["warranty"]) if pd.notna(row.get("warranty")) else None,
                    "network": str(row["network"]) if pd.notna(row.get("network")) else None,
                    "repair_history": str(row["repair_history"]) if pd.notna(row.get("repair_history")) else None,
                    "estimated_resale_price_inr": float(row["estimated_resale_price_inr"]),
                    "is_synthetic": True,
                }
            )

        session.bulk_insert_mappings(DatasetRecord, records_payload)
        catalog_count = rebuild_phone_catalog_for_source(session, source, clean_df)

        session.add(
            DatasetImport(
                source_id=source.id,
                original_filename=PRIMARY_RAW_CSV.name,
                checksum=checksum,
                records_received=validation.report["original_rows"],
                records_valid=validation.report["valid_rows"],
                records_rejected=validation.report["rejected_rows"],
                validation_report=validation.report,
                import_status="completed",
            )
        )

        if owns_session:
            session.commit()
        else:
            session.flush()

        return {
            "status": "imported",
            "source_id": source.id,
            "checksum": checksum,
            "records_in_db": len(records_payload),
            "catalog_entries_in_db": catalog_count,
        }
    except Exception:
        if owns_session:
            session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def list_import_history(limit: int = 25) -> dict[str, Any]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(DatasetImport).order_by(desc(DatasetImport.created_at), desc(DatasetImport.id)).limit(limit)
        ).all()
        total = int(db.scalar(select(func.count(DatasetImport.id))) or 0)

    items = [
        {
            "id": r.id,
            "source_id": r.source_id,
            "filename": r.original_filename,
            "checksum": r.checksum,
            "rows_received": r.records_received,
            "rows_valid": r.records_valid,
            "rows_rejected": r.records_rejected,
            "import_status": r.import_status,
            "imported_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    return {"total": total, "imports": items}
