"""Fair Deal Detector route comparing asking price against model estimates."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.prediction import FairDealRequest
from app.services.valuation_service import audit_fair_deal

router = APIRouter(prefix="/api", tags=["Fair Deal"])


@router.post("/fair-deal")
def post_fair_deal(req: FairDealRequest) -> dict:
    try:
        return audit_fair_deal(
            asking_price_inr=req.asking_price_inr,
            age_years=req.age_years,
            storage_gb=req.storage_gb,
            selected_model=req.selected_model,
            tolerance_pct=req.tolerance_pct,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
