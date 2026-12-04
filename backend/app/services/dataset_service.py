"""Database-backed dataset service reading operational records from SQLAlchemy."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import asc, desc, func, or_, select

from app.db.models import DatasetRecord, DatasetSource
from app.db.session import SessionLocal
from app.ml.data_loader import ADAPTER_REGISTRY
from app.ml.model_registry import registry

RECORD_COLUMNS = [
    "brand", "model", "launch_price_inr", "launch_year", "age_years", "city",
    "seller_type", "ram_gb", "storage_gb", "processor", "display_hz",
    "battery_health_pct", "camera_mp", "condition", "screen_crack", "scratches",
    "box", "charger", "invoice", "warranty", "network", "repair_history",
    "estimated_resale_price_inr",
]


def load_active_dataframe() -> pd.DataFrame:
    """Load active operational records from the SQLAlchemy database into a DataFrame."""
    with SessionLocal() as db:
        rows = db.scalars(
            select(DatasetRecord).order_by(DatasetRecord.id.asc())
        ).all()
        if not rows:
            raise FileNotFoundError("No dataset records found in database. Run backend/scripts/import_dataset.py.")
        data = [{c: getattr(r, c) for c in RECORD_COLUMNS} for r in rows]
        return pd.DataFrame(data)


def get_dataset_summary() -> dict[str, Any]:
    with SessionLocal() as db:
        source = db.scalar(select(DatasetSource).order_by(DatasetSource.id.asc()))
        row_count = int(db.scalar(select(func.count(DatasetRecord.id))) or 0)
        unique_brands = int(db.scalar(select(func.count(func.distinct(DatasetRecord.brand)))) or 0)
        unique_models = int(db.scalar(select(func.count(func.distinct(DatasetRecord.model)))) or 0)
        min_p, avg_p, max_p = db.execute(
            select(
                func.min(DatasetRecord.estimated_resale_price_inr),
                func.avg(DatasetRecord.estimated_resale_price_inr),
                func.max(DatasetRecord.estimated_resale_price_inr),
            )
        ).one()

    df = load_active_dataframe()
    meta = registry.dataset_metadata or {}
    quality = registry.quality_report or {}

    return {
        "dataset_id": meta.get("dataset_id", "phones_primary_v1"),
        "storage_backend": "sqlalchemy_database",
        "row_count": row_count,
        "column_count": len(RECORD_COLUMNS),
        "unique_brands": unique_brands,
        "unique_models": unique_models,
        "is_synthetic": bool(source.is_synthetic) if source else True,
        "disclosure": (
            source.target_semantics
            if source
            else "Synthetic educational Indian smartphone dataset (not verified historical completed sales)."
        ),
        "license": source.license if source else meta.get("license", "Apache-2.0"),
        "source_url": source.source_url if source else meta.get("source_url", ""),
        "checksum": source.checksum if source else meta.get("sha256", ""),
        "quality_report": quality,
        "adapters": [a.to_dict() for a in ADAPTER_REGISTRY.values()],
        "price_stats_inr": {
            "min": float(min_p or 0.0),
            "median": float(df["estimated_resale_price_inr"].median()),
            "mean": round(float(avg_p or 0.0), 2),
            "max": float(max_p or 0.0),
        },
    }


def get_dataset_columns() -> dict[str, Any]:
    df = load_active_dataframe()
    cols = []
    for c in df.columns:
        s = df[c]
        is_num = pd.api.types.is_numeric_dtype(s)
        info: dict[str, Any] = {
            "name": c,
            "dtype": str(s.dtype),
            "kind": "numeric" if is_num else "categorical",
            "missing_count": int(s.isna().sum()),
            "unique_count": int(s.nunique(dropna=True)),
        }
        if is_num:
            info["min"] = float(s.min())
            info["max"] = float(s.max())
            info["median"] = float(s.median())
        else:
            info["sample_values"] = sorted(s.dropna().astype(str).unique().tolist())[:25]
        cols.append(info)
    return {"column_count": len(cols), "columns": cols}


def get_dataset_rows(
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    brand: str | None = None,
    condition: str | None = None,
    storage_gb: int | None = None,
    sort_by: str | None = None,
    sort_dir: str = "desc",
) -> dict[str, Any]:
    with SessionLocal() as db:
        stmt = select(DatasetRecord)
        count_stmt = select(func.count(DatasetRecord.id))

        filters = []
        if brand and brand.lower() != "all":
            filters.append(func.lower(DatasetRecord.brand) == brand.lower())
        if condition and condition.lower() != "all":
            filters.append(func.lower(DatasetRecord.condition) == condition.lower())
        if storage_gb is not None:
            filters.append(DatasetRecord.storage_gb == float(storage_gb))
        if search and search.strip():
            like_q = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(DatasetRecord.brand).like(like_q),
                    func.lower(DatasetRecord.model).like(like_q),
                    func.lower(DatasetRecord.city).like(like_q),
                    func.lower(DatasetRecord.processor).like(like_q),
                    func.lower(DatasetRecord.condition).like(like_q),
                )
            )

        for flt in filters:
            stmt = stmt.where(flt)
            count_stmt = count_stmt.where(flt)

        total_filtered = int(db.scalar(count_stmt) or 0)

        sort_col = getattr(DatasetRecord, sort_by, None) if sort_by in RECORD_COLUMNS else DatasetRecord.id
        order_fn = asc if sort_dir.lower() == "asc" else desc
        offset = max(0, (page - 1) * page_size)

        orm_rows = db.scalars(stmt.order_by(order_fn(sort_col)).offset(offset).limit(page_size)).all()

    records = [{c: getattr(r, c) for c in RECORD_COLUMNS} for r in orm_rows]

    if registry.baseline_artifact is not None and records:
        ols = registry.baseline_artifact["ols_model"]
        X = pd.DataFrame(records)[["age_years", "storage_gb"]].to_numpy(dtype=float)
        preds = ols.predict(X)
        for rec, pred in zip(records, preds):
            rec["ols_predicted_price_inr"] = round(float(pred), 2)
            rec["ols_error_inr"] = round(float(rec["estimated_resale_price_inr"]) - float(pred), 2)

    total_pages = max(1, (total_filtered + page_size - 1) // page_size)
    return {
        "page": page,
        "page_size": page_size,
        "total_filtered_rows": total_filtered,
        "total_pages": total_pages,
        "rows": records,
    }
