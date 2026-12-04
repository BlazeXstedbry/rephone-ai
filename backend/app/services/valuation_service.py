"""Valuation service connecting saved ML artifacts to FastAPI routes."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.ml.explainability import summarize_tree_importances
from app.ml.gradient_descent import fit_numpy_gradient_descent
from app.ml.model_registry import registry
from app.ml.prediction import (
    apply_validation_error_range,
    evaluate_fair_deal,
    format_inr,
    predict_baseline_bundle,
    round_inr_decimal,
)
from app.ml.preprocessing import BASELINE_FEATURES, BASELINE_TARGET
from app.services.dataset_service import load_active_dataframe


def _require_baseline() -> dict[str, Any]:
    if registry.baseline_artifact is None:
        raise RuntimeError("Baseline model artifact is not loaded. Run backend/scripts/train_all.py first.")
    return registry.baseline_artifact


def _require_advanced() -> dict[str, Any]:
    if registry.advanced_artifact is None:
        raise RuntimeError("Advanced model artifact is not loaded. Run backend/scripts/train_all.py first.")
    return registry.advanced_artifact


def predict_basic(age_years: float, storage_gb: float) -> dict[str, Any]:
    artifact = _require_baseline()
    bundle = predict_baseline_bundle(age_years, storage_gb, artifact)
    if registry.advanced_artifact is not None:
        adv = registry.advanced_artifact
        bundle["advanced_feature_importance"] = summarize_tree_importances(
            adv["gini_feature_importance"], adv.get("permutation_importance")
        )
    else:
        bundle["advanced_feature_importance"] = None
    return bundle


def predict_advanced(payload: dict[str, Any]) -> dict[str, Any]:
    adv = _require_advanced()
    feature_cols: list[str] = adv["feature_columns"]
    defaults: dict[str, Any] = adv["defaults"]
    pipeline = adv["pipeline"]

    row: dict[str, Any] = {}
    used_defaults: list[str] = []
    for col in feature_cols:
        val = payload.get(col)
        if val is None or (isinstance(val, str) and not val.strip()):
            row[col] = defaults[col]
            used_defaults.append(col)
        else:
            row[col] = val

    X_df = pd.DataFrame([row], columns=feature_cols)
    pred = float(pipeline.predict(X_df)[0])

    # Also compute baseline OLS reference for transparent side-by-side comparison
    baseline_ref = None
    if registry.baseline_artifact is not None:
        ols = registry.baseline_artifact["ols_model"]
        baseline_ref = round_inr_decimal(ols.predict_single(float(row["age_years"]), float(row["storage_gb"])))

    return {
        "model_version": adv["model_version"],
        "algorithm": adv["algorithm"],
        "predicted_price_inr": round_inr_decimal(pred),
        "formatted_inr": format_inr(pred),
        "baseline_ols_reference_inr": baseline_ref,
        "validation_error_range": apply_validation_error_range(pred, adv["residual_quantiles"]),
        "inputs_used": row,
        "defaulted_optional_fields": used_defaults,
        "explainability": summarize_tree_importances(
            adv["gini_feature_importance"], adv.get("permutation_importance")
        ),
        "dataset_disclosure": (
            "RandomForestRegressor trained on synthetic educational Indian smartphone records (Apache-2.0)."
        ),
    }


def audit_fair_deal(
    asking_price_inr: float,
    age_years: float,
    storage_gb: float,
    selected_model: str = "ols",
    tolerance_pct: float = 7.5,
) -> dict[str, Any]:
    artifact = _require_baseline()
    bundle = predict_baseline_bundle(age_years, storage_gb, artifact)
    use_gd = selected_model.lower() in ("gd", "gradient_descent")
    model_key = "gradient_descent" if use_gd else "ols"
    predicted = float(bundle[model_key]["predicted_price_inr"])

    verdict = evaluate_fair_deal(asking_price_inr, predicted, tolerance_pct=tolerance_pct)
    return {
        "selected_model": model_key,
        "inputs": {
            "asking_price_inr": asking_price_inr,
            "age_years": age_years,
            "storage_gb": storage_gb,
        },
        "verdict": verdict,
        "validation_error_range": bundle["validation_error_range"],
        "ols_prediction_inr": bundle["ols"]["predicted_price_inr"],
        "gd_prediction_inr": bundle["gradient_descent"]["predicted_price_inr"],
        "warnings": bundle["warnings"],
        "dataset_disclosure": bundle["dataset_disclosure"],
    }


def run_math_experiment(
    learning_rate: float,
    iterations: int,
    age_years: float,
    storage_gb: float,
    init_beta0: float = 0.0,
    init_beta1: float = 0.0,
    init_beta2: float = 0.0,
    initial_intercept_inr: float | None = None,
    initial_age_coeff_inr: float | None = None,
    initial_storage_coeff_inr: float | None = None,
) -> dict[str, Any]:
    """Run an isolated NumPy Gradient Descent simulation without mutating production models."""
    artifact = _require_baseline()
    ols_model = artifact["ols_model"]
    scaler = ols_model.scaler

    df = load_active_dataframe()
    X_all = df[BASELINE_FEATURES].to_numpy(dtype=np.float64)
    y_all = df[BASELINE_TARGET].to_numpy(dtype=np.float64)

    # Convert raw-unit INR initial guesses into standardized theta space when provided
    if (
        initial_intercept_inr is not None
        or initial_age_coeff_inr is not None
        or initial_storage_coeff_inr is not None
    ):
        raw_b0 = float(initial_intercept_inr if initial_intercept_inr is not None else scaler.y_mean)
        raw_b1 = float(initial_age_coeff_inr if initial_age_coeff_inr is not None else 0.0)
        raw_b2 = float(initial_storage_coeff_inr if initial_storage_coeff_inr is not None else 0.0)
        age_mean, stor_mean = float(scaler.x_mean[0]), float(scaler.x_mean[1])
        age_scale, stor_scale = float(scaler.x_scale[0]), float(scaler.x_scale[1])
        beta1_s = raw_b1 * age_scale / scaler.y_scale
        beta2_s = raw_b2 * stor_scale / scaler.y_scale
        beta0_s = (raw_b0 + raw_b1 * age_mean + raw_b2 * stor_mean - scaler.y_mean) / scaler.y_scale
        init_theta = np.array([beta0_s, beta1_s, beta2_s], dtype=np.float64)
    else:
        init_theta = np.array([init_beta0, init_beta1, init_beta2], dtype=np.float64)

    exp_gd = fit_numpy_gradient_descent(
        X_all,
        y_all,
        scaler=scaler,
        learning_rate=learning_rate,
        iterations=iterations,
        initial_theta=init_theta,
    )

    diverged = "diverged" in exp_gd.stop_reason or exp_gd.final_loss > exp_gd.initial_loss * 10.0
    warnings: list[str] = []
    if diverged:
        warnings.append(
            f"Unstable learning rate (α = {learning_rate}): optimization diverged ({exp_gd.stop_reason}). "
            "Reduce learning rate below 1.0 (e.g. 0.05–0.25) for stable convergence."
        )
    elif not exp_gd.converged:
        warnings.append(
            f"Maximum iterations ({iterations}) reached before convergence tolerance; "
            "increase iterations or slightly raise learning rate."
        )

    exp_pred = float(exp_gd.predict_single(age_years, storage_gb))
    ols_ref_pred = float(ols_model.predict_single(age_years, storage_gb))

    return {
        "isolated_experiment": True,
        "production_model_modified": False,
        "inputs": {
            "learning_rate": learning_rate,
            "iterations": iterations,
            "age_years": age_years,
            "storage_gb": storage_gb,
            "initial_theta_scaled": [round(float(v), 6) for v in init_theta],
        },
        "converged": exp_gd.converged,
        "diverged": diverged,
        "stop_reason": exp_gd.stop_reason,
        "warnings": warnings,
        "iterations_completed": exp_gd.iterations_completed,
        "initial_loss": exp_gd.initial_loss,
        "final_loss": exp_gd.final_loss,
        "training_time_ms": exp_gd.training_time_ms,
        "final_theta_scaled": [float(v) for v in exp_gd.theta_scaled],
        "final_raw_coefficients": exp_gd.raw_coefficients,
        "ols_reference_coefficients": ols_model.raw_coefficients,
        "ols_reference_equation": ols_model.to_summary_dict()["equation"],
        "equation": exp_gd.to_summary_dict()["equation"],
        "experiment_prediction_inr": round_inr_decimal(exp_pred),
        "experiment_prediction_formatted": format_inr(exp_pred),
        "ols_reference_prediction_inr": round_inr_decimal(ols_ref_pred),
        "ols_reference_formatted": format_inr(ols_ref_pred),
        "prediction_diff_from_ols_inr": round_inr_decimal(abs(exp_pred - ols_ref_pred)),
        "loss_history": exp_gd.loss_history,
        "parameter_history": exp_gd.parameter_history or [],
    }
