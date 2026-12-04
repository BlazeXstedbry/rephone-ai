"""Comprehensive QA Audit End-to-End Test Suite.

Verifies:
- All 20+ core API endpoints under active TestClient lifespan
- Input validation (422) and missing catalog entry (404) handling
- CSV validation & non-mutating retraining rejection of log-scaled/incomplete data
- OLS vs Gradient Descent held-out test parity and separate Random Forest metrics
- Graceful MISSING_CREDENTIALS degradation for external specification & marketplace providers
"""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
import pandas as pd

from app.integrations.base_provider import ProviderStatus
from app.integrations.marketplaces.ebay_browse_provider import EbayBrowseMarketplaceProvider
from app.integrations.phone_spec_provider import PhoneSpecAPIProvider
from app.integrations.web_search_provider import WebSearchSpecProvider
from app.main import app


def _valid_sample_csv_bytes() -> bytes:
    df = pd.DataFrame(
        {
            "age_years": [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 1.0, 2.0, 3.0, 4.0, 2.5],
            "storage_gb": [64, 128, 256, 128, 256, 64, 128, 256, 64, 128, 256, 64, 128, 256, 128],
            "estimated_resale_price_inr": [
                30000, 28000, 27000, 23000, 22000, 18000, 16500, 15000, 11000, 9500, 29000, 21000, 19000, 15500, 20500
            ],
        }
    )
    return df.to_csv(index=False).encode("utf-8")


def test_all_expected_endpoints_and_error_contracts() -> None:
    with TestClient(app) as client:
        # 1. Health & DB status
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["ready"] is True

        db_status = client.get("/api/database/status")
        assert db_status.status_code == 200
        assert db_status.json()["table_counts"]["dataset_records"] == 3000

        # 2. Phone catalogue endpoints + 404 guards
        brands = client.get("/api/phones/brands")
        assert brands.status_code == 200
        assert len(brands.json()["brands"]) >= 5

        search = client.get("/api/phones/search", params={"page": 1, "page_size": 5})
        assert search.status_code == 200
        assert len(search.json()["phones"]) == 5

        phone = client.get("/api/phones/1")
        assert phone.status_code == 200
        assert phone.json()["id"] == 1
        assert client.get("/api/phones/999999").status_code == 404

        variants = client.get("/api/phones/1/variants")
        assert variants.status_code == 200
        assert "variants" in variants.json()
        assert client.get("/api/phones/999999/variants").status_code == 404

        specs = client.get("/api/phones/1/specifications")
        assert specs.status_code == 200
        assert "chipset_name" in specs.json()
        assert client.get("/api/phones/999999/specifications").status_code == 404

        # 3. Dataset summary, rows & validation
        summary = client.get("/api/dataset/summary")
        assert summary.status_code == 200
        assert summary.json()["row_count"] == 3000

        rows = client.get("/api/dataset/rows", params={"page": 1, "page_size": 5})
        assert rows.status_code == 200
        assert len(rows.json()["rows"]) == 5

        valid_csv = _valid_sample_csv_bytes()
        val_ok = client.post(
            "/api/dataset/validate",
            files={"file": ("valid.csv", io.BytesIO(valid_csv), "text/csv")},
        )
        assert val_ok.status_code == 200
        assert val_ok.json()["is_valid"] is True

        # Missing required columns rejected
        missing_col_csv = b"age_years,storage_gb\n2.0,128\n"
        val_missing = client.post(
            "/api/dataset/validate",
            files={"file": ("missing.csv", io.BytesIO(missing_col_csv), "text/csv")},
        )
        assert val_missing.status_code == 200
        assert val_missing.json()["is_valid"] is False

        # Log-scaled external target schema (`normalized_used_price`) rejected
        log_df = pd.DataFrame(
            {
                "age_years": [1.0 + 0.2 * i for i in range(15)],
                "storage_gb": [128] * 15,
                "normalized_used_price": [4.1 + 0.05 * i for i in range(15)],
            }
        )
        val_log = client.post(
            "/api/dataset/validate",
            files={"file": ("logscaled.csv", io.BytesIO(log_df.to_csv(index=False).encode("utf-8")), "text/csv")},
        )
        assert val_log.status_code == 200
        assert val_log.json()["is_valid"] is False

        # 4. Models, formulas, training history
        metrics = client.get("/api/models/metrics")
        assert metrics.status_code == 200
        formulas = client.get("/api/models/formulas")
        assert formulas.status_code == 200
        history = client.get("/api/training/history")
        assert history.status_code == 200
        assert "history" in history.json()

        # 5. Predict basic (200 & 422) and advanced (200)
        pred_basic = client.post("/api/predict/basic", json={"age_years": 2.0, "storage_gb": 128})
        assert pred_basic.status_code == 200
        assert pred_basic.json()["ols"]["predicted_price_inr"] > 0
        assert client.post("/api/predict/basic", json={"age_years": -2.0, "storage_gb": 128}).status_code == 422
        assert client.post("/api/predict/basic", json={"age_years": 2.0, "storage_gb": 0}).status_code == 422

        pred_adv = client.post(
            "/api/predict/advanced",
            json={"brand": "Apple", "age_years": 2.0, "storage_gb": 128, "battery_health_pct": 88},
        )
        assert pred_adv.status_code == 200
        assert pred_adv.json()["predicted_price_inr"] > 0

        # 6. Market insights, depreciation, fair deal, math experiment
        mkt = client.get("/api/market/insights")
        assert mkt.status_code == 200
        assert mkt.json()["empty"] is False

        mkt_empty = client.get("/api/market/insights", params={"brand": "NonExistentBrand"})
        assert mkt_empty.status_code == 200
        assert mkt_empty.json()["empty"] is True

        dep = client.post(
            "/api/depreciation",
            json={"starting_age_years": 2.0, "storage_gb": 128, "selected_model": "ols", "horizon_years": 3},
        )
        assert dep.status_code == 200
        assert len(dep.json()["scenarios"]) == 4

        fd = client.post(
            "/api/fair-deal",
            json={"asking_price_inr": 25000, "age_years": 2.0, "storage_gb": 128, "selected_model": "ols"},
        )
        assert fd.status_code == 200
        assert "verdict" in fd.json()

        math_exp = client.post(
            "/api/math/experiment",
            json={"learning_rate": 0.05, "iterations": 200, "age_years": 2.0, "storage_gb": 128},
        )
        assert math_exp.status_code == 200
        assert math_exp.json()["production_model_modified"] is False

        # 7. Retrain valid (non-promoting) and invalid CSV rejection (422) without mutating active model
        active_before = client.get("/api/health").json()["active_model_version"]
        retrain_ok = client.post(
            "/api/retrain",
            files={"file": ("retrain.csv", io.BytesIO(valid_csv), "text/csv")},
        )
        assert retrain_ok.status_code == 200
        assert retrain_ok.json()["promoted"] is False

        retrain_bad = client.post(
            "/api/retrain",
            files={"file": ("bad.csv", io.BytesIO(missing_col_csv), "text/csv")},
        )
        assert retrain_bad.status_code == 422
        assert client.get("/api/health").json()["active_model_version"] == active_before

        # 8. Marketplace listings without credentials
        listings = client.get("/api/marketplace/listings")
        assert listings.status_code == 200
        lj = listings.json()
        assert lj["available"] is False
        assert lj["listings"] == []
        assert lj["price_label"] == "Current asking prices"


def test_ols_gd_parity_and_advanced_rf_separation() -> None:
    with TestClient(app) as client:
        metrics = client.get("/api/models/metrics").json()
        ols_test = metrics["baseline"]["ols"]["held_out_test"]
        gd_test = metrics["baseline"]["gradient_descent"]["held_out_test"]
        rf_test = metrics["advanced"]["held_out_test"]

        assert abs(ols_test["rmse"] - gd_test["rmse"]) < 1.0
        assert abs(ols_test["r2"] - gd_test["r2"]) < 1e-4
        assert rf_test["r2"] > 0.90
        assert rf_test["rmse"] < ols_test["rmse"]


def test_external_providers_degrade_gracefully_without_credentials(monkeypatch) -> None:
    for var in (
        "PHONE_SPEC_API_URL",
        "PHONE_SPEC_API_KEY",
        "VERTEX_SEARCH_PROJECT_ID",
        "VERTEX_SEARCH_ENGINE_ID",
        "VERTEX_SEARCH_ACCESS_TOKEN",
        "EBAY_OAUTH_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)

    spec_provider = PhoneSpecAPIProvider()
    assert spec_provider.is_configured is False
    assert spec_provider.metadata().status == ProviderStatus.MISSING_CREDENTIALS
    assert spec_provider.lookup_variants("Apple", "iPhone 13") == []

    web_provider = WebSearchSpecProvider()
    assert web_provider.is_configured is False
    assert web_provider.metadata().status == ProviderStatus.MISSING_CREDENTIALS
    assert web_provider.lookup_variants("Apple", "iPhone 13") == []

    ebay_provider = EbayBrowseMarketplaceProvider()
    assert ebay_provider.is_configured is False
    ebay_status = ebay_provider.status()
    assert ebay_status["configured"] is False
    assert ebay_status["status"] == ProviderStatus.MISSING_CREDENTIALS
    assert ebay_status["price_label"] == "Current asking prices"


def test_selected_phone_specs_differentiate_rf_while_baseline_stays_age_storage_only() -> None:
    with TestClient(app) as client:
        apple_list = client.get("/api/phones/search", params={"brand": "Apple", "page": 1, "page_size": 5}).json()["phones"]
        xiaomi_list = client.get("/api/phones/search", params={"brand": "Xiaomi", "page": 1, "page_size": 5}).json()["phones"]
        assert apple_list and xiaomi_list

        apple_spec = client.get(f"/api/phones/{apple_list[0]['id']}/specifications").json()
        xiaomi_spec = client.get(f"/api/phones/{xiaomi_list[0]['id']}/specifications").json()

        # Generic 2-feature baseline uses age + storage only (OLS & GD agree within < ₹1)
        basic = client.post("/api/predict/basic", json={"age_years": 2.0, "storage_gb": 128}).json()
        assert basic["comparison"]["agreement"]["absolute_difference_inr"] < 1.0

        # Passing each selected phone's full catalog specs into 22-feature Random Forest produces distinct prices
        def _adv_for(spec: dict) -> dict:
            res = client.post(
                "/api/predict/advanced",
                json={
                    "brand": spec.get("brand"),
                    "model": spec.get("model"),
                    "launch_price_inr": spec.get("launch_price_inr"),
                    "launch_year": spec.get("launch_year"),
                    "ram_gb": spec.get("ram_gb"),
                    "processor": spec.get("chipset_name") or spec.get("processor"),
                    "display_hz": spec.get("display_hz"),
                    "camera_mp": spec.get("camera_mp"),
                    "age_years": 2.0,
                    "storage_gb": 128,
                    "battery_health_pct": 85,
                    "condition": "Good",
                },
            )
            assert res.status_code == 200
            return res.json()

        apple_rf = _adv_for(apple_spec)
        xiaomi_rf = _adv_for(xiaomi_spec)
        assert apple_rf["predicted_price_inr"] != xiaomi_rf["predicted_price_inr"]
        assert abs(apple_rf["predicted_price_inr"] - xiaomi_rf["predicted_price_inr"]) > 1000.0


def test_db_backed_per_phone_ols_and_gd_differ_across_models_while_converging() -> None:
    with TestClient(app) as client:
        # Unscoped request stays global (3,000 rows)
        global_basic = client.post("/api/predict/basic", json={"age_years": 2.0, "storage_gb": 128}).json()
        assert global_basic["cohort"]["scope"] == "global_dataset"
        assert global_basic["cohort"]["sample_count"] == 3000

        # Device-scoped requests fit real SciPy OLS + NumPy GD on each phone's SQLite dataset_records
        iphone = client.post(
            "/api/predict/basic",
            json={"age_years": 2.0, "storage_gb": 128, "brand": "Apple", "model": "iPhone 14"},
        ).json()
        poco = client.post(
            "/api/predict/basic",
            json={"age_years": 2.0, "storage_gb": 128, "brand": "Xiaomi", "model": "Poco F5"},
        ).json()

        assert iphone["cohort"]["scope"] == "model_cohort"
        assert poco["cohort"]["scope"] == "model_cohort"
        assert iphone["cohort"]["sample_count"] >= 10
        assert poco["cohort"]["sample_count"] >= 10

        # OLS and GD still converge mathematically on each phone's cohort
        assert iphone["comparison"]["agreement"]["absolute_difference_inr"] < 1.0
        assert poco["comparison"]["agreement"]["absolute_difference_inr"] < 1.0

        # Different phones get distinct database-fitted OLS & GD intercepts and prices
        assert iphone["ols"]["raw_coefficients"]["b0_intercept"] != poco["ols"]["raw_coefficients"]["b0_intercept"]
        assert iphone["ols"]["predicted_price_inr"] > poco["ols"]["predicted_price_inr"] + 10000.0
        assert iphone["gradient_descent"]["predicted_price_inr"] > poco["gradient_descent"]["predicted_price_inr"] + 10000.0

        # Depreciation projection also adapts to selected phone cohort
        dep_iphone = client.post(
            "/api/depreciation",
            json={"age_years": 0, "storage_gb": 128, "additional_years": 3, "brand": "Apple", "model": "iPhone 14"},
        ).json()
        dep_poco = client.post(
            "/api/depreciation",
            json={"age_years": 0, "storage_gb": 128, "additional_years": 3, "brand": "Xiaomi", "model": "Poco F5"},
        ).json()
        assert dep_iphone["cohort"]["scope"] == "model_cohort"
        assert dep_iphone["ols_curve"][0]["estimated_price_inr"] > dep_poco["ols_curve"][0]["estimated_price_inr"] + 10000.0


