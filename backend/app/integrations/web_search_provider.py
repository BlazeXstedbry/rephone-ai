"""Priority 4 Provider: Optional Vertex AI Search Adapter (No Deprecated Custom Search JSON API)."""

from __future__ import annotations

import os
import re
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


class WebSearchSpecProvider(BaseSpecProvider):
    """
    Optional Vertex AI Search spec lookup adapter.

    Explicitly does NOT use Google Custom Search JSON API (closed to new customers;
    existing customer sunset deadline: January 1, 2027). Treats all retrieved snippets
    as untrusted data and only records non-ambiguous matches requiring review.
    """

    PROVIDER_NAME = "Vertex AI Search Optional Spec Adapter"

    def __init__(self) -> None:
        self.project_id = os.getenv("VERTEX_SEARCH_PROJECT_ID", "").strip()
        self.engine_id = os.getenv("VERTEX_SEARCH_ENGINE_ID", "").strip()
        self.api_token = os.getenv("VERTEX_SEARCH_ACCESS_TOKEN", "").strip()
        self.last_status = ProviderStatus.CONNECTED if self.is_configured else ProviderStatus.MISSING_CREDENTIALS

    @property
    def is_configured(self) -> bool:
        return bool(self.project_id and self.engine_id and self.api_token)

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider_name=self.PROVIDER_NAME,
            priority=4,
            supported_fields=("chipset_name", "processor", "source_url"),
            source_url=(
                f"https://discoveryengine.googleapis.com/v1/projects/{self.project_id}"
                if self.project_id
                else "Unconfigured (optional Vertex AI Search; Google Custom Search JSON API intentionally excluded)"
            ),
            license_reference="Google Cloud Vertex AI Search on user-configured domains only (env-var auth)",
            auth_required=True,
            rate_limit_rpm=20,
            reliability_score=0.65,
            configured=self.is_configured,
            status=self.last_status if self.is_configured else ProviderStatus.MISSING_CREDENTIALS,
            status_note=(
                "Vertex AI Search configured via environment variables."
                if self.is_configured
                else "Disabled: VERTEX_SEARCH_PROJECT_ID / VERTEX_SEARCH_ENGINE_ID / VERTEX_SEARCH_ACCESS_TOKEN not set."
            ),
        )

    @staticmethod
    def validate_and_extract_result(
        *,
        brand: str,
        model: str,
        snippet_text: str,
        source_url: str,
        regional_variant: str = "Global / Unverified",
    ) -> SpecEnrichmentCandidate | None:
        """Strictly validate a web search snippet as untrusted external data before storage."""
        clean_text = sanitize_untrusted_text(snippet_text, max_len=500)
        clean_url = sanitize_untrusted_text(source_url, max_len=400)
        if not clean_text or not clean_url.startswith(("http://", "https://")):
            return None

        low = clean_text.lower()
        if brand.lower() not in low or model.lower() not in low:
            return None

        # Reject mismatched vendor ecosystems explicitly
        chip_patterns = [
            ("Apple", "A-Series", r"\b(A1[3-9]\s+(?:Bionic|Pro))\b"),
            ("Qualcomm", "Snapdragon", r"\b(Snapdragon\s+[4678](?:\+|\s+Gen\s+\d|\d{2}[G+]*)?)\b"),
            ("MediaTek", "Dimensity", r"\b(Dimensity\s+\d{3,4}(?:\s+(?:Pro|Ultra|Max|\+))?)\b"),
            ("Samsung", "Exynos", r"\b(Exynos\s+\d{3,4})\b"),
            ("Google", "Tensor", r"\b(Tensor\s+G\d)\b"),
        ]
        for mfr, fam, pat in chip_patterns:
            m = re.search(pat, clean_text, flags=re.IGNORECASE)
            if m:
                if brand.strip().lower() == "apple" and mfr != "Apple":
                    return None
                if brand.strip().lower() != "apple" and mfr == "Apple":
                    return None
                return SpecEnrichmentCandidate(
                    brand=brand,
                    model=model,
                    regional_variant=sanitize_untrusted_text(regional_variant, max_len=64) or "Global",
                    chipset_manufacturer=mfr,
                    chipset_family=fam,
                    chipset_name=m.group(1),
                    processor=m.group(1),
                    source_name=WebSearchSpecProvider.PROVIDER_NAME,
                    source_url=clean_url,
                    verification_status="pending_verification",
                    confidence=0.65,
                )
        return None

    def lookup_variants(self, brand: str, model: str) -> list[SpecEnrichmentCandidate]:
        if not self.is_configured:
            self.last_status = ProviderStatus.MISSING_CREDENTIALS
            return []
        url = (
            f"https://discoveryengine.googleapis.com/v1/projects/{self.project_id}"
            f"/locations/global/collections/default_collection/engines/{self.engine_id}"
            ":search"
        )
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.post(
                    url,
                    headers={"Authorization": f"Bearer {self.api_token}", "Content-Type": "application/json"},
                    json={"query": f"{brand} {model} processor chipset specs", "pageSize": 3},
                )
            self.last_status = classify_http_status(resp.status_code)
            if resp.status_code != 200:
                return []
            payload: Any = resp.json()
        except Exception:
            self.last_status = ProviderStatus.TEMPORARILY_UNAVAILABLE
            return []

        results: list[SpecEnrichmentCandidate] = []
        for item in payload.get("results", []):
            doc = item.get("document", {}).get("derivedStructData", {}) if isinstance(item, dict) else {}
            link = doc.get("link", "")
            snippets = doc.get("snippets", [])
            snippet_str = " ".join(s.get("snippet", "") for s in snippets if isinstance(s, dict))
            cand = self.validate_and_extract_result(
                brand=brand,
                model=model,
                snippet_text=snippet_str,
                source_url=link,
            )
            if cand is not None:
                results.append(cand)
        return results
