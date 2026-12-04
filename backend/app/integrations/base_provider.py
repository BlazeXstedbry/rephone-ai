"""Common base interfaces, metadata contracts, and untrusted-text sanitization."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
from typing import Any


def sanitize_untrusted_text(raw: str | None, max_len: int = 160) -> str:
    """Strip control characters, HTML tags, and prompt/command sequences from external strings."""
    if raw is None:
        return ""
    cleaned = re.sub(r"<[^>]*>", " ", str(raw))
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


class ProviderStatus:
    """Standardized external provider connectivity & failure states."""

    CONNECTED = "connected"
    DISABLED = "disabled"
    MISSING_CREDENTIALS = "missing_credentials"
    AUTHENTICATION_FAILED = "authentication_failed"
    RATE_LIMITED = "rate_limited"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"


def classify_http_status(status_code: int) -> str:
    """Map an HTTP response code to a standardized ProviderStatus value."""
    if status_code in (401, 403):
        return ProviderStatus.AUTHENTICATION_FAILED
    if status_code == 429:
        return ProviderStatus.RATE_LIMITED
    if status_code == 200:
        return ProviderStatus.CONNECTED
    return ProviderStatus.TEMPORARILY_UNAVAILABLE


@dataclass(frozen=True)
class ProviderMetadata:
    provider_name: str
    priority: int  # 1=DB, 2=Manufacturer, 3=Licensed Spec API, 4=Permitted Web Search, 5=User Supplied
    supported_fields: tuple[str, ...]
    source_url: str
    license_reference: str
    auth_required: bool
    rate_limit_rpm: int
    reliability_score: float
    configured: bool
    status_note: str
    status: str = ProviderStatus.DISABLED
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "priority": self.priority,
            "supported_fields": list(self.supported_fields),
            "source_url": self.source_url,
            "license_reference": self.license_reference,
            "auth_required": self.auth_required,
            "rate_limit_rpm": self.rate_limit_rpm,
            "reliability_score": self.reliability_score,
            "configured": self.configured,
            "status": self.status,
            "status_note": self.status_note,
            "retrieved_at": self.retrieved_at,
        }


@dataclass
class SpecEnrichmentCandidate:
    brand: str
    model: str
    regional_variant: str
    chipset_manufacturer: str | None = None
    chipset_family: str | None = None
    chipset_name: str | None = None
    processor: str | None = None
    battery_capacity_mah: int | None = None
    display_hz: int | None = None
    camera_mp: int | None = None
    launch_year: int | None = None
    launch_price_inr: float | None = None
    supported_storage_gb: tuple[int, ...] = ()
    supported_ram_gb: tuple[int, ...] = ()
    source_name: str = ""
    source_url: str = ""
    verification_status: str = "verified"
    confidence: float = 0.9
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class BaseSpecProvider(ABC):
    """Contract implemented by all external hardware-specification providers."""

    @abstractmethod
    def metadata(self) -> ProviderMetadata:
        raise NotImplementedError

    @abstractmethod
    def lookup_variants(self, brand: str, model: str) -> list[SpecEnrichmentCandidate]:
        """Return verified/candidate hardware specifications keyed by regional variant."""
        raise NotImplementedError
