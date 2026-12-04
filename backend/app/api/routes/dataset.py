"""Dataset summary, columns, paginated rows, and CSV validation routes."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from app.services.dataset_import import list_import_history
from app.services.dataset_service import (
    get_dataset_columns,
    get_dataset_rows,
    get_dataset_summary,
)
from app.services.device_intelligence_service import (
    get_dataset_missing_values_report,
    get_source_quality_report,
)
from app.services.retraining_service import validate_uploaded_csv

router = APIRouter(prefix="/api/dataset", tags=["Dataset"])


@router.get("/import-history")
def dataset_import_history(limit: int = Query(default=25, ge=1, le=100)) -> dict:
    return list_import_history(limit=limit)


@router.get("/missing-values")
def dataset_missing_values() -> dict:
    return get_dataset_missing_values_report()


@router.get("/source-quality")
def dataset_source_quality() -> dict:
    return get_source_quality_report()


@router.get("/summary")
def dataset_summary() -> dict:
    try:
        return get_dataset_summary()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/columns")
def dataset_columns() -> dict:
    try:
        return get_dataset_columns()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/rows")
def dataset_rows(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: str | None = Query(default=None),
    brand: str | None = Query(default=None),
    condition: str | None = Query(default=None),
    storage_gb: int | None = Query(default=None),
    sort_by: str | None = Query(default=None),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
) -> dict:
    try:
        return get_dataset_rows(
            page=page,
            page_size=page_size,
            search=search,
            brand=brand,
            condition=condition,
            storage_gb=storage_gb,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/validate")
async def dataset_validate(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    result = validate_uploaded_csv(file.filename or "upload.csv", raw)
    return result
