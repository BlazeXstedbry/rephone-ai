"""Database-driven Phone Catalogue, Chipset & Data-Enrichment API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.device_intelligence_service import (
    compute_data_coverage_report,
    get_phone_specifications,
    get_phone_variants,
    list_supported_chipsets,
    sync_and_enrich_database,
)
from app.services.phone_catalog_service import (
    get_catalog_filters,
    get_phone_by_id,
    list_catalog_brands,
    search_phone_catalog,
)

router = APIRouter(prefix="/api/phones", tags=["Phone Catalogue"])


class EnrichRequest(BaseModel):
    force: bool = False


@router.get("/brands")
def get_phone_brands() -> dict:
    return list_catalog_brands()


@router.get("/filters")
def get_phone_filters() -> dict:
    return get_catalog_filters()


@router.get("/chipsets")
def get_phone_chipsets(
    brand: str | None = Query(default=None),
    model: str | None = Query(default=None),
    regional_variant: str | None = Query(default=None),
) -> dict:
    return list_supported_chipsets(brand=brand, model=model, regional_variant=regional_variant)


@router.get("/data-coverage")
def get_phone_data_coverage() -> dict:
    return compute_data_coverage_report()


@router.post("/enrich")
def trigger_phone_enrichment(payload: EnrichRequest | None = None) -> dict:
    force = payload.force if payload is not None else False
    return sync_and_enrich_database(force=force)


@router.get("/search")
def get_phone_search(
    q: str | None = Query(default=None),
    brand: str | None = Query(default=None),
    model: str | None = Query(default=None),
    regional_variant: str | None = Query(default=None),
    storage_gb: int | None = Query(default=None),
    ram_gb: int | None = Query(default=None),
    missing_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=1, le=500),
) -> dict:
    return search_phone_catalog(
        q=q,
        brand=brand,
        model=model,
        regional_variant=regional_variant,
        storage_gb=storage_gb,
        ram_gb=ram_gb,
        missing_only=missing_only,
        page=page,
        page_size=page_size,
    )


@router.get("/{phone_id}/specifications")
def get_phone_specs(phone_id: int) -> dict:
    specs = get_phone_specifications(phone_id)
    if specs is None:
        raise HTTPException(status_code=404, detail=f"Phone catalog entry {phone_id} not found.")
    return specs


@router.get("/{phone_id}/variants")
def get_phone_variant_list(phone_id: int) -> dict:
    variants = get_phone_variants(phone_id)
    if variants is None:
        raise HTTPException(status_code=404, detail=f"Phone catalog entry {phone_id} not found.")
    return variants


@router.get("/{phone_id}")
def get_phone_detail(phone_id: int) -> dict:
    phone = get_phone_by_id(phone_id)
    if phone is None:
        raise HTTPException(status_code=404, detail=f"Phone catalog entry {phone_id} not found.")
    return phone
