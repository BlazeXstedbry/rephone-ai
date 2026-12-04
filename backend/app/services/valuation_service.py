"""Valuation service connecting saved ML artifacts to FastAPI routes."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import func, select

from app.config import GD_DEFAULT_ITERATIONS, GD_DEFAULT_LR
from app.db.models import DatasetRecord, PhoneCatalog
from app.db.session import SessionLocal
from app.ml.evaluation import compute_empirical_residual_quantiles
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
from app.ml.preprocessing import BASELINE_FEATURES, BASELINE_TARGET, fit_standardization
from app.ml.scipy_ols import fit_scipy_ols
from app.services.dataset_service import load_active_dataframe

_COHORT_MIN_ROWS = 10
_COHORT_ARTIFACT_CACHE: dict[tuple[str, str, str], tuple[dict[str, Any], dict[str, Any]]] = {}


def _require_baseline() -> dict[str, Any]:
    if registry.baseline_artifact is None:
        raise RuntimeError("Baseline model artifact is not loaded. Run backend/scripts/train_all.py first.")
    return registry.baseline_artifact


def _require_advanced() -> dict[str, Any]:
    if registry.advanced_artifact is None:
        raise RuntimeError("Advanced model artifact is not loaded. Run backend/scripts/train_all.py first.")
    return registry.advanced_artifact


def _fit_cohort_baseline_artifact(
    rows: list[tuple[float, float, float]],
    model_version: str,
    scope: str,
    label: str,
    brand: str | None,
    model: str | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    X = np.array([[float(r[0]), float(r[1])] for r in rows], dtype=np.float64)
    y = np.array([float(r[2]) for r in rows], dtype=np.float64)

    scaler = fit_standardization(X, y)
    ols_model = fit_scipy_ols(X, y, scaler)
    gd_model = fit_numpy_gradient_descent(
        X, y, scaler, learning_rate=GD_DEFAULT_LR, iterations=GD_DEFAULT_ITERATIONS
    )
    ols_preds = ols_model.predict(X)
    gd_preds = gd_model.predict(X)
    ols_quantiles = compute_empirical_residual_quantiles(y, ols_preds)
    gd_quantiles = compute_empirical_residual_quantiles(y, gd_preds)
    cohort_range_label = (
        f"Estimated residual range (80% empirical quantiles · {len(rows)} SQLite cohort rows)"
    )
    ols_quantiles["label"] = cohort_range_label
    gd_quantiles["label"] = cohort_range_label

    artifact = {
        "model_version": model_version,
        "ols_model": ols_model,
        "gd_model": gd_model,
        "feature_ranges": {
            "age_years": {"min": float(np.min(X[:, 0])), "max": float(np.max(X[:, 0]))},
            "storage_gb": {"min": float(np.min(X[:, 1])), "max": float(np.max(X[:, 1]))},
        },
        "residual_quantiles": {
            "ols": ols_quantiles,
            "gradient_descent": gd_quantiles,
        },
    }
    cohort_info = {
        "scope": scope,
        "label": label,
        "brand": brand,
        "model": model,
        "sample_count": int(len(rows)),
    }
    return artifact, cohort_info


def resolve_baseline_artifact(
    phone_catalog_id: int | None = None,
    brand: str | None = None,
    model: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resolve either a DB-fitted per-phone/per-brand OLS+GD cohort or the global 3,000-row baseline."""
    global_artifact = _require_baseline()
    model_version = str(global_artifact.get("model_version") or "v1.0.0")

    if phone_catalog_id is None and not (brand and brand.strip()) and not (model and model.strip()):
        return global_artifact, {
            "scope": "global_dataset",
            "label": "All 3,000 database records",
            "brand": None,
            "model": None,
            "sample_count": 3000,
        }

    resolved_brand = (brand or "").strip() or None
    resolved_model = (model or "").strip() or None

    with SessionLocal() as db:
        if phone_catalog_id is not None and (not resolved_brand or not resolved_model):
            cat = db.get(PhoneCatalog, int(phone_catalog_id))
            if cat is not None:
                resolved_brand = resolved_brand or cat.brand
                resolved_model = resolved_model or cat.model

        cache_key = (
            model_version,
            (resolved_brand or "").lower(),
            (resolved_model or "").lower(),
        )
        cached = _COHORT_ARTIFACT_CACHE.get(cache_key)
        if cached is not None:
            return cached

        # Tier 1: Exact (brand, model) SQLite cohort
        if resolved_brand and resolved_model:
            model_rows = db.execute(
                select(
                    DatasetRecord.age_years,
                    DatasetRecord.storage_gb,
                    DatasetRecord.estimated_resale_price_inr,
                ).where(
                    func.lower(DatasetRecord.brand) == resolved_brand.lower(),
                    func.lower(DatasetRecord.model) == resolved_model.lower(),
                )
            ).all()
            if len(model_rows) >= _COHORT_MIN_ROWS:
                result = _fit_cohort_baseline_artifact(
                    rows=model_rows,
                    model_version=model_version,
                    scope="model_cohort",
                    label=f"{resolved_brand} {resolved_model} ({len(model_rows)} SQLite records)",
                    brand=resolved_brand,
                    model=resolved_model,
                )
                _COHORT_ARTIFACT_CACHE[cache_key] = result
                return result

        # Tier 2: Brand-level SQLite cohort (useful for custom/unlisted models of a known brand)
        if resolved_brand:
            brand_rows = db.execute(
                select(
                    DatasetRecord.age_years,
                    DatasetRecord.storage_gb,
                    DatasetRecord.estimated_resale_price_inr,
                ).where(func.lower(DatasetRecord.brand) == resolved_brand.lower())
            ).all()
            if len(brand_rows) >= _COHORT_MIN_ROWS:
                result = _fit_cohort_baseline_artifact(
                    rows=brand_rows,
                    model_version=model_version,
                    scope="brand_cohort",
                    label=f"{resolved_brand} brand cohort ({len(brand_rows)} SQLite records)",
                    brand=resolved_brand,
                    model=None,
                )
                _COHORT_ARTIFACT_CACHE[cache_key] = result
                return result

    return global_artifact, {
        "scope": "global_dataset",
        "label": "All 3,000 database records (fallback)",
        "brand": resolved_brand,
        "model": resolved_model,
        "sample_count": 3000,
    }


def predict_basic(
    age_years: float,
    storage_gb: float,
    phone_catalog_id: int | None = None,
    brand: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    artifact, cohort = resolve_baseline_artifact(
        phone_catalog_id=phone_catalog_id,
        brand=brand,
        model=model,
    )
    bundle = predict_baseline_bundle(age_years, storage_gb, artifact)
    bundle["cohort"] = cohort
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
