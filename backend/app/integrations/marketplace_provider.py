"""Marketplace aggregator service ensuring asking prices never enter training targets."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select

from app.db.models import MarketplaceListing
from app.db.session import SessionLocal
from app.integrations.marketplaces.base import MarketplaceListingItem
from app.integrations.marketplaces.ebay_browse_provider import EbayBrowseMarketplaceProvider


def get_marketplace_providers_status() -> list[dict[str, Any]]:
    ebay = EbayBrowseMarketplaceProvider()
    return [ebay.status()]


def query_marketplace_listings(
    *,
    brand: str | None = None,
    model: str | None = None,
    storage_gb: int | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    with SessionLocal() as db:
        stmt = select(MarketplaceListing)
        if brand and brand.lower() != "all":
            stmt = stmt.where(MarketplaceListing.brand.ilike(brand))
        if model and model.lower() != "all":
            stmt = stmt.where(MarketplaceListing.model.ilike(f"%{model}%"))
        if storage_gb is not None:
            stmt = stmt.where(MarketplaceListing.storage_gb == storage_gb)
        rows = db.scalars(stmt.order_by(desc(MarketplaceListing.last_checked_at)).limit(limit)).all()

    providers = get_marketplace_providers_status()
    any_configured = any(p["configured"] for p in providers)
    return {
        "available": any_configured or len(rows) > 0,
        "price_label": "Current asking prices",
        "training_target_isolation_note": (
            "Marketplace active asking prices are strictly stored in marketplace_listings and excluded from completed-sale ML training targets."
        ),
        "providers": providers,
        "count": len(rows),
        "listings": [
            {
                "id": r.id,
                "marketplace_name": r.marketplace_name,
                "brand": r.brand,
                "model": r.model,
                "regional_variant": r.regional_variant,
                "storage_gb": r.storage_gb,
                "ram_gb": r.ram_gb,
                "asking_price": r.asking_price,
                "currency": r.currency,
                "price_label": r.price_label,
                "listing_condition": r.listing_condition,
                "location": r.location,
                "seller_type": r.seller_type,
                "listing_url": r.listing_url,
                "last_checked_at": r.last_checked_at.isoformat() if r.last_checked_at else None,
                "is_available": r.is_available,
            }
            for r in rows
        ],
    }


def refresh_marketplace_listings(*, brand: str, model: str, storage_gb: int | None = None) -> dict[str, Any]:
    ebay = EbayBrowseMarketplaceProvider()
    res = ebay.search_active_listings(brand=brand, model=model, storage_gb=storage_gb)
    if not res.get("available"):
        return {
            "refreshed": False,
            "available": False,
            "price_label": "Current asking prices",
            "reason": res.get("error") or res["provider"]["reason"],
            "inserted": 0,
            "listings": [],
        }

    items: list[MarketplaceListingItem] = res.get("listings", [])
    now = datetime.now(timezone.utc)
    inserted = 0
    with SessionLocal() as db:
        for item in items:
            row = MarketplaceListing(
                marketplace_name=item.marketplace_name,
                brand=item.brand,
                model=item.model,
                regional_variant=item.regional_variant,
                storage_gb=item.storage_gb,
                ram_gb=item.ram_gb,
                asking_price=item.asking_price,
                currency=item.currency,
                price_label="Current asking prices",
                listing_condition=item.listing_condition,
                location=item.location,
                seller_type=item.seller_type,
                listing_url=item.listing_url,
                last_checked_at=now,
                is_available=item.is_available,
                raw_source_id=item.raw_source_id,
            )
            db.add(row)
            inserted += 1
        db.commit()

    return {
        "refreshed": True,
        "available": True,
        "price_label": "Current asking prices",
        "inserted": inserted,
        "listings": query_marketplace_listings(brand=brand, model=model, storage_gb=storage_gb)["listings"],
    }
