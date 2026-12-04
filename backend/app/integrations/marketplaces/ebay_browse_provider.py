"""Authorised eBay Browse API active-listing adapter (gracefully unavailable without credentials)."""

from __future__ import annotations

import os
from typing import Any

import httpx

from app.integrations.base_provider import (
    ProviderStatus,
    classify_http_status,
    sanitize_untrusted_text,
)
from app.integrations.marketplaces.base import BaseMarketplaceProvider, MarketplaceListingItem


class EbayBrowseMarketplaceProvider(BaseMarketplaceProvider):
    """
    eBay Browse API client for active listings ("Current asking prices").

    Does NOT assume completed sales access; results are stored strictly in
    marketplace_listings and never mixed into dataset_records training targets.
    """

    MARKETPLACE_NAME = "eBay Browse API (Active Listings)"
    BROWSE_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"

    def __init__(self) -> None:
        self.oauth_token = os.getenv("EBAY_OAUTH_TOKEN", "").strip()
        self.last_status = ProviderStatus.CONNECTED if self.is_configured else ProviderStatus.MISSING_CREDENTIALS

    @property
    def is_configured(self) -> bool:
        return bool(self.oauth_token)

    def status(self) -> dict[str, Any]:
        return {
            "provider_name": self.MARKETPLACE_NAME,
            "configured": self.is_configured,
            "status": self.last_status if self.is_configured else ProviderStatus.MISSING_CREDENTIALS,
            "price_label": "Current asking prices",
            "auth_required": True,
            "source_url": "https://developer.ebay.com/api-docs/buy/browse/overview.html",
            "reason": (
                "eBay Browse API OAuth token configured."
                if self.is_configured
                else "Live listing lookup disabled: EBAY_OAUTH_TOKEN is not configured in environment. No listings fabricated."
            ),
        }

    @staticmethod
    def parse_response_payload(payload: Any, *, brand: str, model: str, storage_gb: int | None = None) -> list[MarketplaceListingItem]:
        """Validate external JSON response strictly and reject malformed prices/URLs."""
        if not isinstance(payload, dict) or not isinstance(payload.get("itemSummaries"), list):
            raise ValueError("Invalid external marketplace payload: expected dict with 'itemSummaries' list.")

        items: list[MarketplaceListingItem] = []
        for entry in payload["itemSummaries"]:
            if not isinstance(entry, dict):
                continue
            price_obj = entry.get("price")
            if not isinstance(price_obj, dict):
                continue
            try:
                price_val = float(price_obj.get("value", 0))
            except (TypeError, ValueError):
                continue
            currency = sanitize_untrusted_text(price_obj.get("currency"), max_len=12)
            url = sanitize_untrusted_text(entry.get("itemWebUrl"), max_len=500)
            if price_val <= 0 or not currency or not url.startswith(("http://", "https://")):
                continue

            loc_obj = entry.get("itemLocation") if isinstance(entry.get("itemLocation"), dict) else {}
            seller_obj = entry.get("seller") if isinstance(entry.get("seller"), dict) else {}
            items.append(
                MarketplaceListingItem(
                    marketplace_name=EbayBrowseMarketplaceProvider.MARKETPLACE_NAME,
                    brand=brand,
                    model=model,
                    storage_gb=storage_gb,
                    asking_price=price_val,
                    currency=currency,
                    price_label="Current asking prices",
                    listing_condition=sanitize_untrusted_text(entry.get("condition"), max_len=48) or None,
                    location=sanitize_untrusted_text(loc_obj.get("country") or loc_obj.get("city"), max_len=80) or None,
                    seller_type=sanitize_untrusted_text(seller_obj.get("username"), max_len=64) or None,
                    listing_url=url,
                    raw_source_id=sanitize_untrusted_text(entry.get("itemId"), max_len=120) or None,
                )
            )
        return items

    def search_active_listings(
        self,
        *,
        brand: str,
        model: str,
        storage_gb: int | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        if not self.is_configured:
            self.last_status = ProviderStatus.MISSING_CREDENTIALS
            return {
                "available": False,
                "status": self.last_status,
                "provider": self.status(),
                "price_label": "Current asking prices",
                "listings": [],
            }

        query = f"{brand} {model}" + (f" {storage_gb}GB" if storage_gb else "")
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(
                    self.BROWSE_URL,
                    params={"q": query, "limit": min(max(1, limit), 25)},
                    headers={
                        "Authorization": f"Bearer {self.oauth_token}",
                        "X-EBAY-C-MARKETPLACE-ID": os.getenv("EBAY_MARKETPLACE_ID", "EBAY_IN"),
                        "Accept": "application/json",
                    },
                )
            self.last_status = classify_http_status(resp.status_code)
            if resp.status_code != 200:
                return {
                    "available": False,
                    "status": self.last_status,
                    "provider": self.status(),
                    "price_label": "Current asking prices",
                    "error": f"Marketplace API returned HTTP {resp.status_code}.",
                    "listings": [],
                }
            parsed = self.parse_response_payload(resp.json(), brand=brand, model=model, storage_gb=storage_gb)
            return {
                "available": True,
                "status": ProviderStatus.CONNECTED,
                "provider": self.status(),
                "price_label": "Current asking prices",
                "listings": parsed,
            }
        except ValueError as ve:
            self.last_status = ProviderStatus.TEMPORARILY_UNAVAILABLE
            return {
                "available": False,
                "status": self.last_status,
                "provider": self.status(),
                "price_label": "Current asking prices",
                "error": str(ve),
                "listings": [],
            }
        except Exception as exc:
            self.last_status = ProviderStatus.TEMPORARILY_UNAVAILABLE
            return {
                "available": False,
                "status": self.last_status,
                "provider": self.status(),
                "price_label": "Current asking prices",
                "error": f"Marketplace lookup failed: {exc}",
                "listings": [],
            }
