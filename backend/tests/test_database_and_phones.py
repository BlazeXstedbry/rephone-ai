"""Tests for SQLAlchemy database tables, idempotent seeding, Phone Catalogue API, and Valuation History."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from scripts.import_dataset import import_primary_dataset


def test_idempotent_database_seeding_preserves_3000_records() -> None:
    res1 = import_primary_dataset()
    res2 = import_primary_dataset()
    assert res1["records_in_db"] == 3000
    assert res2["records_in_db"] == 3000
    assert res2["status"] == "already_imported_idempotent"
    assert res2["catalog_entries_in_db"] > 0


def test_database_status_and_model_versions_endpoints() -> None:
    with TestClient(app) as client:
        st = client.get("/api/database/status")
        assert st.status_code == 200
        body = st.json()
        assert body["available"] is True
        assert body["dialect"] in ("sqlite", "postgresql")
        assert body["table_counts"]["dataset_records"] == 3000
        assert body["table_counts"]["phone_catalog"] > 0
        assert body["table_counts"]["model_versions"] >= 3
        assert body["table_counts"]["training_runs"] >= 3

        mv = client.get("/api/models/versions")
        assert mv.status_code == 200
        assert mv.json()["count"] >= 3


def test_phone_catalogue_brand_model_variant_search_and_404() -> None:
    with TestClient(app) as client:
        brands = client.get("/api/phones/brands")
        assert brands.status_code == 200
        assert brands.json()["brand_count"] == 11

        filters = client.get("/api/phones/filters")
        assert filters.status_code == 200
        assert 128 in filters.json()["storage_options_gb"]

        search = client.get("/api/phones/search", params={"brand": "Apple", "storage_gb": 128})
        assert search.status_code == 200
        phones = search.json()["phones"]
        assert len(phones) > 0
        first_id = phones[0]["id"]

        detail = client.get(f"/api/phones/{first_id}")
        assert detail.status_code == 200
        assert detail.json()["brand"] == "Apple"
        assert detail.json()["storage_gb"] == 128

        missing = client.get("/api/phones/9999999")
        assert missing.status_code == 404


def test_section_20_full_hackathon_flow_save_and_retrieve_valuation() -> None:
    with TestClient(app) as client:
        # Select an Apple phone variant from DB
        phone = client.get("/api/phones/search", params={"brand": "Apple", "storage_gb": 128}).json()["phones"][0]

        # Run baseline OLS + GD prediction and advanced RF prediction
        basic = client.post("/api/predict/basic", json={"age_years": 2.0, "storage_gb": phone["storage_gb"]}).json()
        adv = client.post(
            "/api/predict/advanced",
            json={
                "brand": phone["brand"],
                "model": phone["model"],
                "launch_price_inr": phone["launch_price_inr"],
                "launch_year": phone["launch_year"],
                "ram_gb": phone["ram_gb"],
                "processor": phone["processor"],
                "display_hz": phone["display_hz"],
                "camera_mp": phone["camera_mp"],
                "age_years": 2.0,
                "storage_gb": phone["storage_gb"],
                "battery_health_pct": 85,
                "condition": "Good",
            },
        ).json()

        # Persist completed valuation into valuation_history
        saved = client.post(
            "/api/valuation/save",
            json={
                "phone_catalog_id": phone["id"],
                "brand": phone["brand"],
                "model": phone["model"],
                "age_years": 2.0,
                "storage_gb": phone["storage_gb"],
                "ram_gb": phone["ram_gb"],
                "condition": "Good",
                "battery_health_pct": 85,
                "scipy_ols_prediction": basic["ols"]["predicted_price_inr"],
                "numpy_gd_prediction": basic["gradient_descent"]["predicted_price_inr"],
                "comparison_estimate": basic["comparison"]["arithmetic_mean_inr"],
                "advanced_prediction": adv["predicted_price_inr"],
                "model_version": "v1.0.0",
            },
        )
        assert saved.status_code == 200
        saved_id = saved.json()["id"]

        hist = client.get("/api/valuation/history", params={"limit": 10})
        assert hist.status_code == 200
        assert any(item["id"] == saved_id for item in hist.json()["items"])
