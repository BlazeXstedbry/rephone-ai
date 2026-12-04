"""Prediction and Valuation History routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.schemas.phone import AdvancedPhoneRequest
from app.schemas.prediction import BasicPredictionRequest, SaveValuationRequest
from app.services.phone_catalog_service import list_valuation_history, save_valuation_record
from app.services.valuation_service import predict_advanced, predict_basic

router = APIRouter(prefix="/api", tags=["Prediction & Valuation"])


@router.post("/predict/basic")
def post_predict_basic(req: BasicPredictionRequest) -> dict:
    try:
        return predict_basic(
            age_years=req.age_years,
            storage_gb=req.storage_gb,
            phone_catalog_id=req.phone_catalog_id,
            brand=req.brand,
            model=req.model,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/predict/advanced")
def post_predict_advanced(req: AdvancedPhoneRequest) -> dict:
    try:
        return predict_advanced(req.model_dump())
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/valuation/history")
def get_valuation_history(limit: int = Query(default=20, ge=1, le=100)) -> dict:
    return list_valuation_history(limit=limit)


@router.post("/valuation/save")
def post_valuation_save(req: SaveValuationRequest) -> dict:
    return save_valuation_record(req.model_dump())
