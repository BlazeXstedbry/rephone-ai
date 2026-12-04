"""Depreciation projection route backed by saved baseline OLS & GD models."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.prediction import DepreciationRequest
from app.services.depreciation_service import get_depreciation_projection

router = APIRouter(prefix="/api", tags=["Depreciation"])


@router.post("/depreciation")
def post_depreciation(req: DepreciationRequest) -> dict:
    try:
        return get_depreciation_projection(
            starting_age_years=float(req.starting_age_years or 2.0),
            storage_gb=req.storage_gb,
            selected_model=req.selected_model,
            horizon_years=int(req.horizon_years or 3),
            phone_catalog_id=req.phone_catalog_id,
            brand=req.brand,
            model=req.model,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
