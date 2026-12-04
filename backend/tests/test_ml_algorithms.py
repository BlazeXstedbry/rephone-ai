"""Tests for SciPy OLS, manual NumPy GD, formula recovery, metrics, RF, and artifact loading."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.ml.evaluation import compute_regression_metrics
from app.ml.gradient_descent import fit_numpy_gradient_descent
from app.ml.model_registry import ModelRegistry
from app.ml.preprocessing import fit_standardization, predict_raw_formula
from app.ml.scipy_ols import fit_scipy_ols
from app.ml.train_advanced import train_and_evaluate_advanced
from app.ml.train_baseline import create_reproducible_split_indices


def _make_synthetic_linear_data(n: int = 200) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(42)
    age = rng.uniform(0.0, 5.0, size=n)
    storage = rng.choice([64.0, 128.0, 256.0, 512.0], size=n)
    noise = rng.normal(0.0, 350.0, size=n)
    y = 32000.0 - 4200.0 * age + 25.0 * storage + noise
    return np.column_stack([age, storage]), y


def test_scipy_ols_and_numpy_gd_converge_and_reconstruct_formula() -> None:
    X, y = _make_synthetic_linear_data(240)
    tr, te = create_reproducible_split_indices(len(y))
    scaler = fit_standardization(X[tr], y[tr])

    ols = fit_scipy_ols(X[tr], y[tr], scaler)
    gd = fit_numpy_gradient_descent(X[tr], y[tr], scaler, learning_rate=0.05, iterations=5000)

    assert gd.converged is True
    assert gd.final_loss < gd.initial_loss
    assert ols.numerical_rank == 3

    ols_preds = ols.predict(X[te])
    gd_preds = gd.predict(X[te])
    raw_ols = predict_raw_formula(X[te], ols.raw_coefficients)
    raw_gd = predict_raw_formula(X[te], gd.raw_coefficients)

    assert np.max(np.abs(ols_preds - raw_ols)) < 1e-6
    assert np.max(np.abs(gd_preds - raw_gd)) < 1e-6
    assert np.max(np.abs(ols_preds - gd_preds)) < 0.5

    m_ols = compute_regression_metrics(y[te], ols_preds)
    assert m_ols["r2"] > 0.95


def test_advanced_random_forest_trains_and_evaluates() -> None:
    rng = np.random.default_rng(42)
    n = 120
    df = pd.DataFrame(
        {
            "brand": rng.choice(["Apple", "Samsung", "OnePlus"], size=n),
            "launch_price_inr": rng.choice([30000, 55000, 80000], size=n),
            "age_years": rng.uniform(0, 4, size=n),
            "storage_gb": rng.choice([64, 128, 256], size=n),
            "battery_health_pct": rng.integers(70, 100, size=n),
            "condition": rng.choice(["Excellent", "Good", "Fair"], size=n),
        }
    )
    df["estimated_resale_price_inr"] = (
        df["launch_price_inr"] * 0.65 - df["age_years"] * 3800 + df["storage_gb"] * 12
    ).clip(lower=4000)

    tr, te = create_reproducible_split_indices(n)
    out = train_and_evaluate_advanced(df, tr, te, model_version="test-rf")
    assert out is not None
    assert out["metrics"]["held_out_test"]["r2"] > 0.70
    assert len(out["artifact"]["gini_feature_importance"]) >= 4


def test_persisted_artifacts_reload_cleanly() -> None:
    fresh = ModelRegistry()
    fresh.load_all()
    status = fresh.health_status()
    assert status["baseline_model_loaded"] is True
    assert status["advanced_model_loaded"] is True
    assert status["metrics_loaded"] is True
