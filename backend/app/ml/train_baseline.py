"""Reproducible training & fair evaluation pipeline for SciPy OLS and NumPy Gradient Descent."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, KFold, train_test_split

from app.config import GD_DEFAULT_ITERATIONS, GD_DEFAULT_LR, RANDOM_SEED, TEST_SIZE
from app.ml.evaluation import (
    compute_batch_model_comparison,
    compute_empirical_residual_quantiles,
    compute_median_baseline_metrics,
    compute_regression_metrics,
)
from app.ml.gradient_descent import fit_numpy_gradient_descent
from app.ml.preprocessing import (
    BASELINE_FEATURES,
    BASELINE_TARGET,
    fit_standardization,
    predict_raw_formula,
)
from app.ml.scipy_ols import fit_scipy_ols


def create_reproducible_split_indices(
    n_samples: int,
    test_size: float = TEST_SIZE,
    random_state: int = RANDOM_SEED,
) -> tuple[np.ndarray, np.ndarray]:
    """Create reproducible train/test index arrays shared across all models."""
    indices = np.arange(n_samples)
    train_idx, test_idx = train_test_split(
        indices, test_size=test_size, random_state=random_state, shuffle=True
    )
    return np.asarray(train_idx, dtype=int), np.asarray(test_idx, dtype=int)


def _run_five_fold_cv(X_train: np.ndarray, y_train: np.ndarray) -> dict[str, Any]:
    """5-fold CV strictly on the training split (never touching held-out test rows)."""
    kf = KFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED)
    ols_maes, ols_rmses, ols_r2s = [], [], []
    gd_maes, gd_rmses, gd_r2s = [], [], []

    for tr, va in kf.split(X_train):
        scaler = fit_standardization(X_train[tr], y_train[tr])
        ols_m = fit_scipy_ols(X_train[tr], y_train[tr], scaler)
        gd_m = fit_numpy_gradient_descent(
            X_train[tr], y_train[tr], scaler, learning_rate=GD_DEFAULT_LR, iterations=GD_DEFAULT_ITERATIONS
        )
        m_ols = compute_regression_metrics(y_train[va], ols_m.predict(X_train[va]))
        m_gd = compute_regression_metrics(y_train[va], gd_m.predict(X_train[va]))
        ols_maes.append(m_ols["mae"])
        ols_rmses.append(m_ols["rmse"])
        ols_r2s.append(m_ols["r2"])
        gd_maes.append(m_gd["mae"])
        gd_rmses.append(m_gd["rmse"])
        gd_r2s.append(m_gd["r2"])

    return {
        "n_splits": 5,
        "ols": {
            "mae_mean": round(float(np.mean(ols_maes)), 2),
            "rmse_mean": round(float(np.mean(ols_rmses)), 2),
            "r2_mean": round(float(np.mean(ols_r2s)), 6),
        },
        "gradient_descent": {
            "mae_mean": round(float(np.mean(gd_maes)), 2),
            "rmse_mean": round(float(np.mean(gd_rmses)), 2),
            "r2_mean": round(float(np.mean(gd_r2s)), 6),
        },
    }


def _run_grouped_model_validation(df: pd.DataFrame) -> dict[str, Any] | None:
    """Secondary experiment: GroupKFold by phone model to study unseen-model generalization."""
    if "model" not in df.columns or df["model"].nunique() < 5:
        return None
    X = df[BASELINE_FEATURES].to_numpy(dtype=np.float64)
    y = df[BASELINE_TARGET].to_numpy(dtype=np.float64)
    groups = df["model"].astype(str).to_numpy()
    gkf = GroupKFold(n_splits=5)

    maes, rmses, r2s = [], [], []
    for tr, va in gkf.split(X, y, groups=groups):
        scaler = fit_standardization(X[tr], y[tr])
        ols_m = fit_scipy_ols(X[tr], y[tr], scaler)
        m = compute_regression_metrics(y[va], ols_m.predict(X[va]))
        maes.append(m["mae"])
        rmses.append(m["rmse"])
        r2s.append(m["r2"])

    return {
        "group_column": "model",
        "unique_groups": int(df["model"].nunique()),
        "n_splits": 5,
        "ols_mae_mean": round(float(np.mean(maes)), 2),
        "ols_rmse_mean": round(float(np.mean(rmses)), 2),
        "ols_r2_mean": round(float(np.mean(r2s)), 6),
    }


def train_and_evaluate_baseline(
    df: pd.DataFrame,
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    learning_rate: float = GD_DEFAULT_LR,
    iterations: int = GD_DEFAULT_ITERATIONS,
    model_version: str = "v1.0.0",
    dataset_checksum: str = "",
    dataset_source: str = "primary_inr_synthetic_3000",
) -> dict[str, Any]:
    """Evaluate SciPy OLS & NumPy GD on held-out split, then fit deployment models on full data."""
    X_all = df[BASELINE_FEATURES].to_numpy(dtype=np.float64)
    y_all = df[BASELINE_TARGET].to_numpy(dtype=np.float64)

    X_train, y_train = X_all[train_idx], y_all[train_idx]
    X_test, y_test = X_all[test_idx], y_all[test_idx]

    # 1. Held-out evaluation (training-only scaler)
    eval_scaler = fit_standardization(X_train, y_train)
    eval_ols = fit_scipy_ols(X_train, y_train, eval_scaler)
    eval_gd = fit_numpy_gradient_descent(
        X_train, y_train, eval_scaler, learning_rate=learning_rate, iterations=iterations
    )

    ols_test_preds = eval_ols.predict(X_test)
    gd_test_preds = eval_gd.predict(X_test)

    # Verify exact raw-unit formula reconstruction on held-out test set
    ols_raw_check = float(np.max(np.abs(ols_test_preds - predict_raw_formula(X_test, eval_ols.raw_coefficients))))
    gd_raw_check = float(np.max(np.abs(gd_test_preds - predict_raw_formula(X_test, eval_gd.raw_coefficients))))
    if ols_raw_check > 1e-6 or gd_raw_check > 1e-6:
        raise RuntimeError(f"Raw formula reconstruction mismatch: OLS={ols_raw_check}, GD={gd_raw_check}")

    ols_test_metrics = compute_regression_metrics(y_test, ols_test_preds)
    gd_test_metrics = compute_regression_metrics(y_test, gd_test_preds)
    ols_train_metrics = compute_regression_metrics(y_train, eval_ols.predict(X_train))
    gd_train_metrics = compute_regression_metrics(y_train, eval_gd.predict(X_train))
    median_baseline = compute_median_baseline_metrics(y_train, y_test)
    batch_comparison = compute_batch_model_comparison(
        ols_test_preds, gd_test_preds, eval_ols.raw_coefficients, eval_gd.raw_coefficients
    )
    residual_quantiles = {
        "ols": compute_empirical_residual_quantiles(y_test, ols_test_preds),
        "gradient_descent": compute_empirical_residual_quantiles(y_test, gd_test_preds),
    }

    cv_metrics = _run_five_fold_cv(X_train, y_train) if len(X_train) >= 25 else None
    grouped_metrics = _run_grouped_model_validation(df)

    # Sample held-out residuals & parity points for Model Laboratory diagnostics (max 150 points)
    sample_n = min(150, len(y_test))
    sample_idxs = np.linspace(0, len(y_test) - 1, num=sample_n, dtype=int)
    parity_samples = [
        {
            "actual_inr": round(float(y_test[i]), 2),
            "ols_pred_inr": round(float(ols_test_preds[i]), 2),
            "gd_pred_inr": round(float(gd_test_preds[i]), 2),
            "ols_residual_inr": round(float(y_test[i] - ols_test_preds[i]), 2),
            "age_years": float(X_test[i, 0]),
            "storage_gb": float(X_test[i, 1]),
        }
        for i in sample_idxs
    ]

    # 2. Final deployment models trained on ALL accepted training data
    deploy_scaler = fit_standardization(X_all, y_all)
    deploy_ols = fit_scipy_ols(X_all, y_all, deploy_scaler)
    deploy_gd = fit_numpy_gradient_descent(
        X_all, y_all, deploy_scaler, learning_rate=learning_rate, iterations=iterations
    )

    feature_ranges = {
        "age_years": {"min": float(np.min(X_all[:, 0])), "max": float(np.max(X_all[:, 0]))},
        "storage_gb": {"min": float(np.min(X_all[:, 1])), "max": float(np.max(X_all[:, 1]))},
        "estimated_resale_price_inr": {"min": float(np.min(y_all)), "max": float(np.max(y_all))},
    }

    trained_at = datetime.now(timezone.utc).isoformat()

    artifact = {
        "model_version": model_version,
        "trained_at_utc": trained_at,
        "dataset_checksum": dataset_checksum,
        "dataset_source": dataset_source,
        "feature_names": list(BASELINE_FEATURES),
        "target_name": BASELINE_TARGET,
        "feature_ranges": feature_ranges,
        "residual_quantiles": residual_quantiles,
        "ols_model": deploy_ols,
        "gd_model": deploy_gd,
        "eval_ols_summary": eval_ols.to_summary_dict(),
        "eval_gd_summary": eval_gd.to_summary_dict(),
        "deploy_ols_summary": deploy_ols.to_summary_dict(),
        "deploy_gd_summary": deploy_gd.to_summary_dict(),
        "split_info": {
            "train_rows": int(len(train_idx)),
            "test_rows": int(len(test_idx)),
            "total_deploy_rows": int(len(df)),
            "test_size": float(len(test_idx) / len(df)),
            "random_seed": RANDOM_SEED,
        },
    }

    metrics = {
        "model_version": model_version,
        "trained_at_utc": trained_at,
        "split_info": artifact["split_info"],
        "naive_median_baseline": median_baseline,
        "ols": {
            "held_out_test": ols_test_metrics,
            "train": ols_train_metrics,
            "training_time_ms": eval_ols.training_time_ms,
            "raw_formula_max_error": ols_raw_check,
            "deploy_summary": deploy_ols.to_summary_dict(),
            "eval_summary": eval_ols.to_summary_dict(),
        },
        "gradient_descent": {
            "held_out_test": gd_test_metrics,
            "train": gd_train_metrics,
            "training_time_ms": eval_gd.training_time_ms,
            "raw_formula_max_error": gd_raw_check,
            "deploy_summary": deploy_gd.to_summary_dict(),
            "eval_summary": eval_gd.to_summary_dict(),
        },
        "model_comparison_held_out": batch_comparison,
        "residual_quantiles": residual_quantiles,
        "cross_validation_5fold_train_only": cv_metrics,
        "grouped_model_validation": grouped_metrics,
        "parity_samples": parity_samples,
    }

    loss_history = {
        "model_version": model_version,
        "eval_run": {
            "learning_rate": eval_gd.learning_rate,
            "iterations_completed": eval_gd.iterations_completed,
            "converged": eval_gd.converged,
            "stop_reason": eval_gd.stop_reason,
            "history": eval_gd.loss_history,
        },
        "deploy_run": {
            "learning_rate": deploy_gd.learning_rate,
            "iterations_completed": deploy_gd.iterations_completed,
            "converged": deploy_gd.converged,
            "stop_reason": deploy_gd.stop_reason,
            "history": deploy_gd.loss_history,
        },
    }

    return {
        "artifact": artifact,
        "metrics": metrics,
        "loss_history": loss_history,
    }
