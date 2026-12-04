"""Separate live marketplace active-listing routes (kept strictly separate from training targets)."""

from __future__ import annotations

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.integrations.marketplace_provider import (
    query_marketplace_listings,
    refresh_marketplace_listings,
)

router = APIRouter(prefix="/api/marketplace", tags=["Marketplace Listings"])


class MarketplaceRefreshRequest(BaseModel):
    brand: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    storage_gb: int | None = Field(default=None, gt=0, le=4096)


@router.get("/search")
def search_marketplace(
    brand: str | None = Query(default=None),
    model: str | None = Query(default=None),
    storage_gb: int | None = Query(default=None, gt=0, le=4096),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    return query_marketplace_listings(
        brand=brand,
        model=model,
        storage_gb=storage_gb,
        limit=limit,
    )


@router.get("/listings")
def list_marketplace_listings(
    brand: str | None = Query(default=None),
    model: str | None = Query(default=None),
    storage_gb: int | None = Query(default=None, gt=0, le=4096),
    limit: int = Query(default=25, ge=1, le=100),
) -> dict:
    return query_marketplace_listings(
        brand=brand,
        model=model,
        storage_gb=storage_gb,
        limit=limit,
    )


@router.post("/refresh")
def trigger_marketplace_refresh(payload: MarketplaceRefreshRequest) -> dict:
    return refresh_marketplace_listings(
        brand=payload.brand,
        model=payload.model,
        storage_gb=payload.storage_gb,
    )
