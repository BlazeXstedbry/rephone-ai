"""Database-backed phone catalog & valuation history service."""

from __future__ import annotations

from typing import Any

from sqlalchemy import desc, func, or_, select

from app.db.models import (
    DatasetImport,
    DatasetRecord,
    DatasetSource,
    ModelVersion,
    PhoneCatalog,
    TrainingRun,
    UserFeedback,
    ValuationHistory,
)
from app.db.session import SessionLocal, engine
from app.ml.prediction import format_inr


def get_database_status() -> dict[str, Any]:
    with SessionLocal() as db:
        counts = {
            "dataset_sources": int(db.scalar(select(func.count(DatasetSource.id))) or 0),
            "dataset_records": int(db.scalar(select(func.count(DatasetRecord.id))) or 0),
            "phone_catalog": int(db.scalar(select(func.count(PhoneCatalog.id))) or 0),
            "valuation_history": int(db.scalar(select(func.count(ValuationHistory.id))) or 0),
            "model_versions": int(db.scalar(select(func.count(ModelVersion.id))) or 0),
            "training_runs": int(db.scalar(select(func.count(TrainingRun.id))) or 0),
            "dataset_imports": int(db.scalar(select(func.count(DatasetImport.id))) or 0),
            "user_feedback": int(db.scalar(select(func.count(UserFeedback.id))) or 0),
        }
    return {
        "available": True,
        "dialect": engine.dialect.name,
        "table_counts": counts,
    }


def list_catalog_brands() -> dict[str, Any]:
    with SessionLocal() as db:
        rows = db.execute(
            select(
                PhoneCatalog.brand,
                func.count(func.distinct(PhoneCatalog.model)).label("model_count"),
                func.count(PhoneCatalog.id).label("variant_count"),
                func.sum(PhoneCatalog.sample_count).label("record_count"),
            )
            .group_by(PhoneCatalog.brand)
            .order_by(desc("record_count"), PhoneCatalog.brand.asc())
        ).all()

    brands = [
        {
            "brand": str(r.brand),
            "model_count": int(r.model_count),
            "variant_count": int(r.variant_count),
            "record_count": int(r.record_count or 0),
        }
        for r in rows
    ]
    return {"brand_count": len(brands), "brands": brands}


def get_catalog_filters() -> dict[str, Any]:
    with SessionLocal() as db:
        brands = [r[0] for r in db.execute(select(func.distinct(PhoneCatalog.brand)).order_by(PhoneCatalog.brand)).all() if r[0]]
        storages = [int(r[0]) for r in db.execute(select(func.distinct(PhoneCatalog.storage_gb)).order_by(PhoneCatalog.storage_gb)).all() if r[0] is not None]
        rams = [int(r[0]) for r in db.execute(select(func.distinct(PhoneCatalog.ram_gb)).order_by(PhoneCatalog.ram_gb)).all() if r[0] is not None]
        conditions = [r[0] for r in db.execute(select(func.distinct(DatasetRecord.condition)).order_by(DatasetRecord.condition)).all() if r[0]]
        cities = [r[0] for r in db.execute(select(func.distinct(DatasetRecord.city)).order_by(DatasetRecord.city)).all() if r[0]]

    return {
        "brands": brands,
        "storage_options_gb": storages,
        "ram_options_gb": rams,
        "conditions": conditions,
        "cities": cities,
    }


def _serialize_phone(p: PhoneCatalog) -> dict[str, Any]:
    checked = [
        p.brand,
        p.model,
        p.regional_variant,
        p.storage_gb,
        p.ram_gb,
        p.chipset_manufacturer,
        p.chipset_name,
        p.launch_year,
        p.launch_price_inr,
        p.display_hz,
        p.camera_mp,
        p.battery_capacity_mah,
    ]
    completeness_pct = round((sum(1 for x in checked if x is not None and str(x).strip() != "") / len(checked)) * 100.0, 1)
    return {
        "id": p.id,
        "brand": p.brand,
        "normalized_brand": p.normalized_brand,
        "model": p.model,
        "normalized_model": p.normalized_model,
        "regional_variant": p.regional_variant,
        "display_name": f"{p.brand} {p.model} · {p.regional_variant} ({p.ram_gb}GB / {p.storage_gb}GB)",
        "storage_gb": p.storage_gb,
        "ram_gb": p.ram_gb,
        "chipset_manufacturer": p.chipset_manufacturer,
        "chipset_family": p.chipset_family,
        "chipset_name": p.chipset_name,
        "processor": p.chipset_name or p.processor,
        "launch_year": p.launch_year,
        "launch_price_inr": p.launch_price_inr,
        "display_hz": p.display_hz,
        "camera_mp": p.camera_mp,
        "battery_capacity_mah": p.battery_capacity_mah,
        "sample_count": p.sample_count,
        "source_id": p.source_id,
        "source_url": p.source_url,
        "verification_status": p.verification_status,
        "data_confidence": p.data_confidence,
        "completeness_pct": completeness_pct,
        "is_verified_catalog_entry": bool(p.is_verified_catalog_entry),
        "is_synthetic": bool(p.is_synthetic),
        "catalog_metadata": p.catalog_metadata or {},
    }


def search_phone_catalog(
    q: str | None = None,
    brand: str | None = None,
    model: str | None = None,
    regional_variant: str | None = None,
    storage_gb: int | None = None,
    ram_gb: int | None = None,
    missing_only: bool = False,
    page: int = 1,
    page_size: int = 40,
) -> dict[str, Any]:
    with SessionLocal() as db:
        stmt = select(PhoneCatalog)
        count_stmt = select(func.count(PhoneCatalog.id))

        filters = []
        if brand and brand.lower() != "all":
            filters.append(func.lower(PhoneCatalog.brand) == brand.lower())
        if model and model.lower() != "all":
            filters.append(func.lower(PhoneCatalog.model) == model.lower())
        if regional_variant and regional_variant.lower() != "all":
            filters.append(PhoneCatalog.regional_variant == regional_variant)
        if storage_gb is not None:
            filters.append(PhoneCatalog.storage_gb == storage_gb)
        if ram_gb is not None:
            filters.append(PhoneCatalog.ram_gb == ram_gb)
        if missing_only:
            filters.append(
                or_(
                    PhoneCatalog.chipset_name.is_(None),
                    PhoneCatalog.battery_capacity_mah.is_(None),
                    PhoneCatalog.verification_status != "verified",
                )
            )
        if q and q.strip():
            like_q = f"%{q.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(PhoneCatalog.brand).like(like_q),
                    func.lower(PhoneCatalog.model).like(like_q),
                    func.lower(PhoneCatalog.processor).like(like_q),
                    func.lower(PhoneCatalog.chipset_name).like(like_q),
                )
            )

        for flt in filters:
            stmt = stmt.where(flt)
            count_stmt = count_stmt.where(flt)

        total = int(db.scalar(count_stmt) or 0)
        offset = max(0, (page - 1) * page_size)
        items = db.scalars(
            stmt.order_by(
                PhoneCatalog.brand.asc(),
                PhoneCatalog.model.asc(),
                PhoneCatalog.regional_variant.asc(),
                PhoneCatalog.storage_gb.asc(),
                PhoneCatalog.ram_gb.asc(),
            )
            .offset(offset)
            .limit(page_size)
        ).all()

    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "phones": [_serialize_phone(p) for p in items],
    }


def get_phone_by_id(phone_id: int) -> dict[str, Any] | None:
    with SessionLocal() as db:
        p = db.get(PhoneCatalog, phone_id)
        return _serialize_phone(p) if p is not None else None


def save_valuation_record(payload: dict[str, Any]) -> dict[str, Any]:
    with SessionLocal() as db:
        catalog_id = payload.get("phone_catalog_id")
        if catalog_id is not None and db.get(PhoneCatalog, catalog_id) is None:
            catalog_id = None

        rec = ValuationHistory(
            phone_catalog_id=catalog_id,
            brand=payload.get("brand"),
            model=payload.get("model"),
            age_years=float(payload["age_years"]),
            storage_gb=float(payload["storage_gb"]),
            ram_gb=float(payload["ram_gb"]) if payload.get("ram_gb") is not None else None,
            condition=payload.get("condition"),
            battery_health_pct=float(payload["battery_health_pct"]) if payload.get("battery_health_pct") is not None else None,
            asking_price_inr=float(payload["asking_price_inr"]) if payload.get("asking_price_inr") is not None else None,
            scipy_ols_prediction=float(payload["scipy_ols_prediction"]),
            numpy_gd_prediction=float(payload["numpy_gd_prediction"]),
            comparison_estimate=float(payload["comparison_estimate"]),
            advanced_prediction=float(payload["advanced_prediction"]) if payload.get("advanced_prediction") is not None else None,
            model_version=str(payload.get("model_version", "v1.0.0")),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)

    return _serialize_valuation(rec)


def _serialize_valuation(v: ValuationHistory) -> dict[str, Any]:
    return {
        "id": v.id,
        "phone_catalog_id": v.phone_catalog_id,
        "brand": v.brand,
        "model": v.model,
        "age_years": v.age_years,
        "storage_gb": v.storage_gb,
        "ram_gb": v.ram_gb,
        "condition": v.condition,
        "battery_health_pct": v.battery_health_pct,
        "asking_price_inr": v.asking_price_inr,
        "scipy_ols_prediction": v.scipy_ols_prediction,
        "scipy_ols_formatted": format_inr(v.scipy_ols_prediction),
        "numpy_gd_prediction": v.numpy_gd_prediction,
        "numpy_gd_formatted": format_inr(v.numpy_gd_prediction),
        "comparison_estimate": v.comparison_estimate,
        "comparison_formatted": format_inr(v.comparison_estimate),
        "advanced_prediction": v.advanced_prediction,
        "advanced_formatted": format_inr(v.advanced_prediction) if v.advanced_prediction is not None else None,
        "model_version": v.model_version,
        "created_at": v.created_at.isoformat() if v.created_at else None,
    }


def list_valuation_history(limit: int = 20) -> dict[str, Any]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(ValuationHistory).order_by(desc(ValuationHistory.created_at), desc(ValuationHistory.id)).limit(limit)
        ).all()
        total = int(db.scalar(select(func.count(ValuationHistory.id))) or 0)
    return {"total": total, "items": [_serialize_valuation(r) for r in rows]}


def list_model_versions() -> dict[str, Any]:
    with SessionLocal() as db:
        rows = db.scalars(select(ModelVersion).order_by(desc(ModelVersion.id))).all()
    items = [
        {
            "id": m.id,
            "model_name": m.model_name,
            "model_type": m.model_type,
            "version": m.version,
            "artifact_path": m.artifact_path,
            "dataset_checksum": m.dataset_checksum,
            "training_run_id": m.training_run_id,
            "mae": m.mae,
            "rmse": m.rmse,
            "r2": m.r2,
            "is_active": m.is_active,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in rows
    ]
    return {"count": len(items), "versions": items}
