"""Priority 3 Provider: Optional Licensed Phone Specification API Adapter."""

from __future__ import annotations

import os
from typing import Any

import httpx

from app.integrations.base_provider import (
    BaseSpecProvider,
    ProviderMetadata,
    ProviderStatus,
    SpecEnrichmentCandidate,
    classify_http_status,
    sanitize_untrusted_text,
)


class PhoneSpecAPIProvider(BaseSpecProvider):
    """Calls a properly licensed external phone-spec API when configured via environment variables."""

    PROVIDER_NAME = "Licensed Phone Specification API"

    def __init__(self) -> None:
        self.api_url = os.getenv("PHONE_SPEC_API_URL", "").strip()
        self.api_key = os.getenv("PHONE_SPEC_API_KEY", "").strip()
        self.last_status = ProviderStatus.CONNECTED if self.is_configured else ProviderStatus.MISSING_CREDENTIALS

    @property
    def is_configured(self) -> bool:
        return bool(self.api_url and self.api_key)

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider_name=self.PROVIDER_NAME,
            priority=3,
            supported_fields=("chipset_manufacturer", "chipset_family", "chipset_name", "processor", "battery_capacity_mah"),
            source_url=self.api_url or "Unconfigured (set PHONE_SPEC_API_URL & PHONE_SPEC_API_KEY)",
            license_reference="Licensed third-party specification API (no unauthorized HTML scraping)",
            auth_required=True,
            rate_limit_rpm=30,
            reliability_score=0.88,
            configured=self.is_configured,
            status=self.last_status if self.is_configured else ProviderStatus.MISSING_CREDENTIALS,
            status_note=(
                "Configured and ready."
                if self.is_configured
                else "Not configured: PHONE_SPEC_API_URL / PHONE_SPEC_API_KEY not set in environment."
            ),
        )

    def lookup_variants(self, brand: str, model: str) -> list[SpecEnrichmentCandidate]:
        if not self.is_configured:
            self.last_status = ProviderStatus.MISSING_CREDENTIALS
            return []
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(
                    self.api_url,
                    params={"brand": brand, "model": model},
                    headers={"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"},
                )
            self.last_status = classify_http_status(resp.status_code)
            if resp.status_code != 200:
                return []
            payload: Any = resp.json()
        except Exception:
            self.last_status = ProviderStatus.TEMPORARILY_UNAVAILABLE
            return []

        items = payload if isinstance(payload, list) else payload.get("results", []) if isinstance(payload, dict) else []
        results: list[SpecEnrichmentCandidate] = []
        for item in items[:5]:
            if not isinstance(item, dict):
                continue
            item_brand = sanitize_untrusted_text(item.get("brand"))
            item_model = sanitize_untrusted_text(item.get("model"))
            chipset = sanitize_untrusted_text(item.get("chipset_name") or item.get("processor"))
            if not chipset:
                continue
            if item_brand and item_brand.lower() != brand.strip().lower():
                continue
            if item_model and model.strip().lower() not in item_model.lower():
                continue
            results.append(
                SpecEnrichmentCandidate(
                    brand=brand,
                    model=model,
                    regional_variant=sanitize_untrusted_text(item.get("regional_variant") or "Global") or "Global",
                    chipset_manufacturer=sanitize_untrusted_text(item.get("chipset_manufacturer")) or None,
                    chipset_family=sanitize_untrusted_text(item.get("chipset_family")) or None,
                    chipset_name=chipset,
                    processor=chipset,
                    source_name=self.PROVIDER_NAME,
                    source_url=sanitize_untrusted_text(item.get("source_url") or self.api_url, max_len=400),
                    verification_status="source_available",
                    confidence=0.86,
                )
            )
        return results
