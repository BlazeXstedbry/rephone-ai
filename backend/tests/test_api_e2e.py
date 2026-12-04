"""End-to-end FastAPI API and Phase 22 acceptance test suite."""

from __future__ import annotations

import io
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.ml.model_registry import registry


def test_health_and_models_endpoints() -> None:
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["ready"] is True

        m = client.get("/api/models/metrics")
        assert m.status_code == 200
        assert "baseline" in m.json() and "advanced" in m.json()

        f = client.get("/api/models/formulas")
        assert f.status_code == 200
        assert "ols" in f.json() and "gradient_descent" in f.json()

        d = client.get("/api/models/diagnostics")
        assert d.status_code == 200
        assert len(d.json()["loss_history"]["deploy_run"]["history"]) > 5


def test_phase_22_end_to_end_acceptance_age_2_storage_128() -> None:
    with TestClient(app) as client:
        # 1-9. Baseline prediction, formulas, agreement, metrics, explainability, validation range
        pred_res = client.post("/api/predict/basic", json={"age_years": 2, "storage_gb": 128})
        assert pred_res.status_code == 200
        pred = pred_res.json()
        assert pred["ols"]["predicted_price_inr"] > 0
        assert pred["gradient_descent"]["predicted_price_inr"] > 0
        assert pred["comparison"]["agreement"]["absolute_difference_inr"] < 1.0
        assert pred["ols"]["explainability"]["reconstruction_error_inr"] == 0.0
        assert pred["validation_error_range"]["upper_inr"] > pred["validation_error_range"]["lower_inr"]

        # 10. Depreciation scenarios
        dep_res = client.post(
            "/api/depreciation",
            json={"starting_age_years": 2, "storage_gb": 128, "selected_model": "ols", "horizon_years": 3},
        )
        assert dep_res.status_code == 200
        assert len(dep_res.json()["scenarios"]) == 4

        # 11-12. Fair Deal Detector
        fd_res = client.post(
            "/api/fair-deal",
            json={"asking_price_inr": 25000, "age_years": 2, "storage_gb": 128, "selected_model": "ols"},
        )
        assert fd_res.status_code == 200
        assert fd_res.json()["verdict"]["classification"] in (
            "below_estimated_value",
            "close_to_estimated_value",
            "above_estimated_value",
        )

        # 13. Market Intelligence
        mkt = client.get("/api/market/insights")
        assert mkt.status_code == 200
        assert mkt.json()["title"] == "Dataset Market Insights"
        assert mkt.json()["dataset_statistics"]["row_count"] == 3000

        # 14. Dataset Explorer pagination & filtering
        ds = client.get("/api/dataset/rows", params={"page": 1, "page_size": 10, "brand": "Apple"})
        assert ds.status_code == 200
        assert len(ds.json()["rows"]) == 10

        # Advanced Random Forest prediction
        adv = client.post(
            "/api/predict/advanced",
            json={"brand": "Apple", "age_years": 2, "storage_gb": 128, "battery_health_pct": 85},
        )
        assert adv.status_code == 200
        assert adv.json()["predicted_price_inr"] > 0


def test_invalid_inputs_return_422_and_missing_artifact_returns_503() -> None:
    with TestClient(app) as client:
        bad = client.post("/api/predict/basic", json={"age_years": -1, "storage_gb": 128})
        assert bad.status_code == 422

        saved = registry.baseline_artifact
        try:
            registry.baseline_artifact = None
            unavail = client.post("/api/predict/basic", json={"age_years": 2, "storage_gb": 128})
            assert unavail.status_code == 503
        finally:
            registry.baseline_artifact = saved


def test_isolated_math_experiment_does_not_mutate_production() -> None:
    with TestClient(app) as client:
        before = client.get("/api/models/formulas").json()["ols"]["raw_coefficients"]
        exp = client.post(
            "/api/math/experiment",
            json={"learning_rate": 0.08, "iterations": 300, "age_years": 2, "storage_gb": 128},
        )
        assert exp.status_code == 200
        assert exp.json()["production_model_modified"] is False
        after = client.get("/api/models/formulas").json()["ols"]["raw_coefficients"]
        assert before == after


def test_csv_validation_and_candidate_retraining_does_not_overwrite_active() -> None:
    df = pd.DataFrame(
        {
            "age_years": [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 1, 2, 3, 4, 2.5],
            "storage_gb": [64, 128, 256, 128, 256, 64, 128, 256, 64, 128, 256, 64, 128, 256, 128],
            "estimated_resale_price_inr": [30000, 28000, 27000, 23000, 22000, 18000, 16500, 15000, 11000, 9500, 29000, 21000, 19000, 15500, 20500],
        }
    )
    csv_bytes = df.to_csv(index=False).encode("utf-8")

    with TestClient(app) as client:
        active_before = client.get("/api/health").json()["active_model_version"]
        val_res = client.post("/api/dataset/validate", files={"file": ("sample.csv", io.BytesIO(csv_bytes), "text/csv")})
        assert val_res.status_code == 200
        assert val_res.json()["is_valid"] is True

        ret_res = client.post("/api/retrain", files={"file": ("sample.csv", io.BytesIO(csv_bytes), "text/csv")})
        assert ret_res.status_code == 200
        assert ret_res.json()["promoted"] is False

        active_after = client.get("/api/health").json()["active_model_version"]
        assert active_before == active_after
        assert client.get("/api/training/history").status_code == 200


def test_upgraded_market_filters_depreciation_and_math_divergence() -> None:
    with TestClient(app) as client:
        # Filtered Market Intelligence
        mkt_filtered = client.get(
            "/api/market/insights",
            params={"brand": "Apple", "storage_gb": 128},
        )
        assert mkt_filtered.status_code == 200
        mf = mkt_filtered.json()
        assert mf["empty"] is False
        assert mf["display_heading"] == "Dataset Intelligence"
        assert 0 < mf["dataset_statistics"]["row_count"] < 3000
        assert len(mf["ols_reference_curve"]) == 6
        assert "brands" in mf["available_filters"]

        # Empty filter state
        mkt_empty = client.get(
            "/api/market/insights",
            params={"brand": "Apple", "city": "Atlantis"},
        )
        assert mkt_empty.status_code == 200
        assert mkt_empty.json()["empty"] is True
        assert mkt_empty.json()["dataset_statistics"]["row_count"] == 0

        # Depreciation with age_years + additional_years and both OLS/GD curves
        dep = client.post(
            "/api/depreciation",
            json={"age_years": 2.0, "storage_gb": 256, "additional_years": 4},
        )
        assert dep.status_code == 200
        dj = dep.json()
        assert len(dj["ols_curve"]) == 5
        assert len(dj["gd_curve"]) == 5
        assert len(dj["warnings"]) >= 1  # age 6 > 5 triggers extrapolation warning

        # Math experiment with raw INR initial guesses + parameter_history
        exp_custom = client.post(
            "/api/math/experiment",
            json={
                "learning_rate": 0.1,
                "iterations": 250,
                "age_years": 2.0,
                "storage_gb": 128,
                "initial_intercept_inr": 25000,
                "initial_age_coeff_inr": -2000,
                "initial_storage_coeff_inr": 10,
            },
        )
        assert exp_custom.status_code == 200
        ej = exp_custom.json()
        assert len(ej["parameter_history"]) > 3
        assert ej["diverged"] is False

        # Unstable learning rate returns safe divergence warning without crashing
        exp_div = client.post(
            "/api/math/experiment",
            json={"learning_rate": 2.5, "iterations": 60, "age_years": 2.0, "storage_gb": 128},
        )
        assert exp_div.status_code == 200
        dj_div = exp_div.json()
        assert dj_div["diverged"] is True
        assert len(dj_div["warnings"]) >= 1

