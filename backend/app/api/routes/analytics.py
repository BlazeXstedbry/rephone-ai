"""Dataset Intelligence / Market Insights route with full multi-dimension filters."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services.analytics_service import compute_market_insights

router = APIRouter(prefix="/api/market", tags=["Market Intelligence"])


@router.get("/insights")
def get_market_insights(
    brand: str | None = Query(default=None),
    storage_gb: int | None = Query(default=None),
    age_years: float | None = Query(default=None),
    condition: str | None = Query(default=None),
    city: str | None = Query(default=None),
) -> dict:
    try:
        return compute_market_insights(
            brand=brand,
            storage_gb=storage_gb,
            age_years=age_years,
            condition=condition,
            city=city,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
