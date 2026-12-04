"""Base marketplace integration contract separating active asking prices from completed sales."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MarketplaceListingItem:
    marketplace_name: str
    brand: str
    model: str
    asking_price: float
    currency: str
    price_label: str = "Current asking prices"  # Never "Completed sale prices"
    regional_variant: str | None = None
    storage_gb: int | None = None
    ram_gb: int | None = None
    listing_condition: str | None = None
    location: str | None = None
    seller_type: str | None = None
    listing_url: str | None = None
    listing_timestamp: str | None = None
    is_available: bool = True
    raw_source_id: str | None = None


class BaseMarketplaceProvider(ABC):
    @abstractmethod
    def status(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def search_active_listings(
        self,
        *,
        brand: str,
        model: str,
        storage_gb: int | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        raise NotImplementedError
