"""Phase 12 comprehensive test suite: Missing data, dependent selectors, enrichment provenance, ML modes, and marketplace isolation."""

from __future__ import annotations

import pandas as pd
import numpy as np
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.models import (
    DataConflict,
    DatasetRecord,
    DatasetSource,
    PhoneCatalog,
    SpecificationEnrichmentLog,
)
from app.db.session import SessionLocal
from app.integrations.base_provider import SpecEnrichmentCandidate
from app.integrations.marketplaces.ebay_browse_provider import EbayBrowseMarketplaceProvider
from app.integrations.web_search_provider import WebSearchSpecProvider
from app.main import app
from app.ml.train_advanced import train_and_evaluate_advanced
from app.ml.validation import validate_and_clean_dataframe
from app.services.device_intelligence_service import _apply_candidate_to_entry


def test_missing_data_baseline_exclusion_and_optional_handling() -> None:
    df = pd.DataFrame(
        {
            "brand": ["Apple", "Samsung", None] * 6,
            "model": ["iPhone 13", "Galaxy S22", "Pixel 7"] * 6,
            "age_years": [1.0, np.nan, 2.0] + [1.5 + 0.1 * i for i in range(15)],
            "storage_gb": [128, 256, -64] + [128] * 15,
            "ram_gb": [np.nan, 8, 8] + [8] * 15,
            "processor": [None, "Snapdragon 8 Gen 1", "Tensor G2"] * 6,
            "condition": ["Good"] * 18,
            "estimated_resale_price_inr": [30000, 25000, np.nan] + [20000 + i * 450 for i in range(15)],
        }
    )
    val = validate_and_clean_dataframe(df)
    assert val.is_valid is True
    assert val.report["excluded_count"] == 2
    excluded_feats = {e["missing_feature"] for e in val.report["excluded_rows"]}
    assert "age_years" in excluded_feats
    assert "storage_gb" in excluded_feats or "estimated_resale_price_inr" in excluded_feats

    # Fit RandomForest with training-only median + indicator & "Unknown / Not recorded" categorical fill
    idx = np.arange(len(val.cleaned_df))
    res = train_and_evaluate_advanced(val.cleaned_df, idx[:12], idx[12:], model_version="v-test-missing")
    assert res is not None
    assert res["artifact"]["defaults"]["processor"] == "Unknown / Not recorded"


def test_phone_selector_vendor_isolation_and_regional_variants() -> None:
    with TestClient(app) as client:
        # Unknown phone returns 404
        assert client.get("/api/phones/9999999/specifications").status_code == 404
        # Invalid storage rejected with 422
        assert client.post("/api/predict/basic", json={"age_years": 2, "storage_gb": -128}).status_code == 422

        # Apple returns ONLY Apple devices & Apple A-series chipsets (zero MediaTek)
        apple = client.get("/api/phones/search", params={"brand": "Apple", "page_size": 200}).json()
        assert apple["total"] > 0
        for p in apple["phones"]:
            assert p["brand"] == "Apple"
            assert "MediaTek" not in (p.get("chipset_manufacturer") or "")
            assert "Dimensity" not in (p.get("chipset_name") or "")

        apple_chips = client.get("/api/phones/chipsets", params={"brand": "Apple"}).json()
        assert apple_chips["count"] >= 4
        assert all(c["chipset_manufacturer"] == "Apple" for c in apple_chips["chipsets"])

        # Samsung Galaxy S22 distinguishes Snapdragon vs Exynos regional variants
        s22 = client.get("/api/phones/search", params={"brand": "Samsung", "model": "Galaxy S22"}).json()
        assert s22["total"] >= 2
        s22_variants = client.get(f"/api/phones/{s22['phones'][0]['id']}/variants").json()
        regions = {v["regional_variant"]: v["chipset_name"] for v in s22_variants["variants"]}
        assert any("Snapdragon" in chip for chip in regions.values())
        assert any("Exynos" in chip for chip in regions.values())

        # Exact specifications endpoint returns manufacturer, family, chipset_name, verification_status
        spec = client.get(f"/api/phones/{s22['phones'][0]['id']}/specifications").json()
        assert spec["chipset_name"] is not None
        assert spec["verification_status"] == "verified"

        # Xiaomi returns actual supported Xiaomi variants
        xiaomi = client.get("/api/phones/search", params={"brand": "Xiaomi", "page_size": 100}).json()
        assert xiaomi["total"] > 0
        assert all(p["brand"] == "Xiaomi" for p in xiaomi["phones"])


def test_enrichment_provenance_conflict_protection_and_search_validation() -> None:
    # Untrusted search snippet validation rejects cross-vendor mismatches (Apple + Dimensity)
    bad_cand = WebSearchSpecProvider.validate_and_extract_result(
        brand="Apple",
        model="iPhone 15",
        snippet_text="Apple iPhone 15 runs MediaTek Dimensity 9200",
        source_url="https://example.com/spec",
    )
    assert bad_cand is None

    good_cand = WebSearchSpecProvider.validate_and_extract_result(
        brand="Apple",
        model="iPhone 15",
        snippet_text="<b>Apple iPhone 15</b> powered by A16 Bionic SoC",
        source_url="https://example.com/iphone15",
    )
    assert good_cand is not None and good_cand.chipset_name == "A16 Bionic"

    # Verified catalogue entries cannot be overwritten by lower-confidence incoming sources; conflict logged instead
    with SessionLocal() as db:
        iphone_row = db.scalar(select(PhoneCatalog).where(PhoneCatalog.brand == "Apple", PhoneCatalog.verification_status == "verified"))
        assert iphone_row is not None
        orig_chip = iphone_row.chipset_name
        low_conf = SpecEnrichmentCandidate(
            brand="Apple",
            model=iphone_row.model,
            regional_variant=iphone_row.regional_variant,
            chipset_name="A99 FakeChip",
            source_name="Low Confidence Blog",
            source_url="https://example.com/blog",
            verification_status="pending_verification",
            confidence=0.40,
        )
        before_conflicts = int(db.scalar(select(func.count(DataConflict.id))) or 0)
        enriched, added_conflicts = _apply_candidate_to_entry(db, iphone_row, low_conf, iphone_row.updated_at)
        assert enriched is False
        assert added_conflicts == 1
        assert iphone_row.chipset_name == orig_chip
        db.rollback()  # Keep test DB clean

        # Coverage & provenance tables contain real non-empty logs
        log_count = int(db.scalar(select(func.count(SpecificationEnrichmentLog.id))) or 0)
        assert log_count > 0
        assert int(db.scalar(select(func.count(DatasetSource.id))) or 0) >= 1


def test_valuation_modes_coverage_and_marketplace_separation() -> None:
    with TestClient(app) as client:
        cov = client.get("/api/phones/data-coverage").json()
        assert cov["dataset_records_total"] == 3000
        assert cov["summary_cards"]["chipset_completeness_pct"] == 100.0
        assert cov["summary_cards"]["brand_coverage"] == 11
        assert cov["summary_cards"]["model_coverage"] == 38

        mv = client.get("/api/dataset/missing-values").json()
        assert len(mv["missing_values_by_field"]) >= 15

        sq = client.get("/api/dataset/source-quality").json()
        assert len(sq["external_providers"]) >= 3

        # Device-aware RF handles missing optional specs cleanly while baseline stays untouched
        adv = client.post("/api/predict/advanced", json={"brand": "Samsung", "age_years": 2.0, "storage_gb": 128}).json()
        assert adv["predicted_price_inr"] > 0
        assert len(adv["defaulted_optional_fields"]) > 0

        # Marketplace listings stay strictly separated from dataset_records & unavailable cleanly without credentials
        mkt = client.get("/api/marketplace/listings").json()
        assert mkt["price_label"] == "Current asking prices"
        assert mkt["available"] is False
        assert mkt["count"] == 0

        ref = client.post("/api/marketplace/refresh", json={"brand": "Apple", "model": "iPhone 13", "storage_gb": 128}).json()
        assert ref["available"] is False
        assert ref["price_label"] == "Current asking prices"

    # Malformed external marketplace JSON is strictly rejected
    try:
        EbayBrowseMarketplaceProvider.parse_response_payload({"unexpected": []}, brand="Apple", model="iPhone 13")
        assert False, "Expected ValueError on malformed payload"
    except ValueError:
        pass


def test_variant_ram_storage_consistency_no_cross_product_fabrication() -> None:
    """Variants returned for any phone ID must match exact rows in phone_catalog (never cross-multiplied)."""
    with SessionLocal() as db:
        brands = list(db.scalars(select(PhoneCatalog.brand).distinct()).all())
        assert len(brands) == 11

    with TestClient(app) as client:
        for brand_name in ("Apple", "Nothing", "OnePlus"):
            res = client.get("/api/phones/search", params={"brand": brand_name, "page_size": 10}).json()
            assert res["phones"]
            sample_phone = res["phones"][0]
            var_res = client.get(f"/api/phones/{sample_phone['id']}/variants").json()
            returned_pairs = {
                (v["regional_variant"], v["storage_gb"], v["ram_gb"])
                for v in var_res["variants"]
            }
            with SessionLocal() as db:
                db_pairs = set(
                    db.execute(
                        select(
                            PhoneCatalog.regional_variant,
                            PhoneCatalog.storage_gb,
                            PhoneCatalog.ram_gb,
                        ).where(
                            PhoneCatalog.brand == sample_phone["brand"],
                            PhoneCatalog.model == sample_phone["model"],
                        )
                    ).all()
                )
            assert returned_pairs == db_pairs


def test_external_provider_standardized_statuses(monkeypatch) -> None:
    """All external providers report explicit connectivity & HTTP error states cleanly without fabricating data."""
    from types import SimpleNamespace
    import httpx
    from app.integrations.base_provider import ProviderStatus
    from app.integrations.manufacturer_provider import ManufacturerSpecProvider
    from app.integrations.phone_spec_provider import PhoneSpecAPIProvider

    assert ManufacturerSpecProvider().metadata().status == ProviderStatus.CONNECTED

    # Unconfigured by default -> missing_credentials
    monkeypatch.delenv("PHONE_SPEC_API_URL", raising=False)
    monkeypatch.delenv("PHONE_SPEC_API_KEY", raising=False)
    monkeypatch.delenv("EBAY_OAUTH_TOKEN", raising=False)
    monkeypatch.delenv("VERTEX_SEARCH_PROJECT_ID", raising=False)
    assert PhoneSpecAPIProvider().metadata().status == ProviderStatus.MISSING_CREDENTIALS
    assert WebSearchSpecProvider().metadata().status == ProviderStatus.MISSING_CREDENTIALS
    assert EbayBrowseMarketplaceProvider().status()["status"] == ProviderStatus.MISSING_CREDENTIALS

    # Simulate HTTP 401 -> authentication_failed and HTTP 429 -> rate_limited
    monkeypatch.setenv("PHONE_SPEC_API_URL", "https://example.invalid/specs")
    monkeypatch.setenv("PHONE_SPEC_API_KEY", "test-key")
    spec_prov = PhoneSpecAPIProvider()

    class _MockClient:
        def __init__(self, status_code: int) -> None:
            self._status = status_code

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            return SimpleNamespace(status_code=self._status, json=lambda: {})

    monkeypatch.setattr(httpx, "Client", lambda **kw: _MockClient(401))
    assert spec_prov.lookup_variants("Apple", "iPhone 15") == []
    assert spec_prov.metadata().status == ProviderStatus.AUTHENTICATION_FAILED

    monkeypatch.setattr(httpx, "Client", lambda **kw: _MockClient(429))
    assert spec_prov.lookup_variants("Apple", "iPhone 15") == []
    assert spec_prov.metadata().status == ProviderStatus.RATE_LIMITED

    monkeypatch.setenv("EBAY_OAUTH_TOKEN", "test-oauth")
    ebay_prov = EbayBrowseMarketplaceProvider()
    monkeypatch.setattr(httpx, "Client", lambda **kw: _MockClient(401))
    res = ebay_prov.search_active_listings(brand="Apple", model="iPhone 15")
    assert res["available"] is False
    assert res["status"] == ProviderStatus.AUTHENTICATION_FAILED

