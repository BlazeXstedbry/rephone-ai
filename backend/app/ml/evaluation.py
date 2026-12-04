"""Pure NumPy evaluation metrics, model agreement, empirical residual intervals, and CV."""

from __future__ import annotations

from typing import Any

import numpy as np

EPSILON = 1e-9


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute MAE, MSE, RMSE, R², and MedAE with zero-variance & non-finite guards."""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)

    if yt.shape != yp.shape or yt.size == 0:
        raise ValueError("y_true and y_pred must be non-empty arrays of identical shape.")
    if not (np.all(np.isfinite(yt)) and np.all(np.isfinite(yp))):
        raise ValueError("Non-finite values encountered in metric calculation.")

    residuals = yt - yp
    abs_err = np.abs(residuals)
    mae = float(np.mean(abs_err))
    mse = float(np.mean(residuals ** 2))
    rmse = float(np.sqrt(mse))
    medae = float(np.median(abs_err))

    sse = float(np.sum(residuals ** 2))
    sst = float(np.sum((yt - np.mean(yt)) ** 2))
    if sst <= EPSILON:
        r2 = 0.0
    else:
        r2 = float(1.0 - (sse / sst))

    return {
        "mae": round(mae, 4),
        "mse": round(mse, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 6),
        "medae": round(medae, 4),
    }


def compute_median_baseline_metrics(y_train: np.ndarray, y_test: np.ndarray) -> dict[str, Any]:
    """Naive baseline predicting the training-set median for every held-out test row."""
    median_val = float(np.median(np.asarray(y_train, dtype=np.float64)))
    preds = np.full_like(np.asarray(y_test, dtype=np.float64), fill_value=median_val)
    metrics = compute_regression_metrics(y_test, preds)
    return {
        "median_prediction_inr": round(median_val, 2),
        **metrics,
    }


def compute_model_agreement(
    ols_pred: float,
    gd_pred: float,
    warn_threshold_pct: float = 5.0,
) -> dict[str, Any]:
    """Compare single predictions from OLS and Gradient Descent."""
    abs_diff = float(abs(ols_pred - gd_pred))
    denom = max(abs(float(ols_pred)), EPSILON)
    pct_diff = float((abs_diff / denom) * 100.0)

    if pct_diff <= 0.1:
        status = "exact_alignment"
    elif pct_diff <= warn_threshold_pct:
        status = "close_agreement"
    else:
        status = "high_disagreement_warning"

    return {
        "absolute_difference_inr": round(abs_diff, 4),
        "percentage_difference": round(pct_diff, 6),
        "agreement_threshold_pct": float(warn_threshold_pct),
        "status": status,
        "high_disagreement": pct_diff > warn_threshold_pct,
    }


def compute_batch_model_comparison(
    ols_preds: np.ndarray,
    gd_preds: np.ndarray,
    ols_raw: dict[str, float],
    gd_raw: dict[str, float],
) -> dict[str, float]:
    """Quantify prediction and parameter alignment across a held-out evaluation set."""
    diff = np.abs(np.asarray(ols_preds, dtype=np.float64) - np.asarray(gd_preds, dtype=np.float64))
    return {
        "mean_abs_prediction_diff_inr": round(float(np.mean(diff)), 6),
        "max_abs_prediction_diff_inr": round(float(np.max(diff)), 6),
        "intercept_diff_inr": round(abs(ols_raw["b0_intercept"] - gd_raw["b0_intercept"]), 6),
        "age_coeff_diff_inr": round(abs(ols_raw["b1_age_years"] - gd_raw["b1_age_years"]), 6),
        "storage_coeff_diff_inr": round(abs(ols_raw["b2_storage_gb"] - gd_raw["b2_storage_gb"]), 6),
    }


def compute_empirical_residual_quantiles(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    lower_q: float = 0.10,
    upper_q: float = 0.90,
) -> dict[str, float]:
    """Compute held-out empirical residual quantiles (y_true - y_pred).

    Labeled strictly as an 'Estimated validation-error range', not a calibrated confidence interval.
    """
    residuals = np.asarray(y_true, dtype=np.float64) - np.asarray(y_pred, dtype=np.float64)
    q_low = float(np.quantile(residuals, lower_q))
    q_high = float(np.quantile(residuals, upper_q))
    q_med = float(np.quantile(residuals, 0.50))
    return {
        "lower_quantile": lower_q,
        "upper_quantile": upper_q,
        "q_low_inr": round(q_low, 2),
        "q_median_inr": round(q_med, 2),
        "q_high_inr": round(q_high, 2),
        "label": "Estimated validation-error range (80% empirical held-out residual quantiles)",
    }
