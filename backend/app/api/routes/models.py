"""Model metrics, learned formulas, diagnostics, and advanced-feature metadata routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.ml.model_registry import registry
from app.services.phone_catalog_service import list_model_versions

router = APIRouter(prefix="/api/models", tags=["Models"])


@router.get("/versions")
def get_model_versions() -> dict:
    return list_model_versions()


@router.get("/metrics")
def get_model_metrics() -> dict:
    if registry.model_metrics is None:
        raise HTTPException(status_code=503, detail="Model metrics artifact not found. Run scripts/train_all.py.")
    return registry.model_metrics


@router.get("/formulas")
def get_model_formulas() -> dict:
    if registry.baseline_artifact is None:
        raise HTTPException(status_code=503, detail="Baseline model artifact not loaded.")
    return {
        "model_version": registry.baseline_artifact["model_version"],
        "trained_at_utc": registry.baseline_artifact["trained_at_utc"],
        "feature_names": registry.baseline_artifact["feature_names"],
        "target_name": registry.baseline_artifact["target_name"],
        "feature_ranges": registry.baseline_artifact["feature_ranges"],
        "ols": registry.baseline_artifact["deploy_ols_summary"],
        "gradient_descent": registry.baseline_artifact["deploy_gd_summary"],
        "eval_ols": registry.baseline_artifact["eval_ols_summary"],
        "eval_gradient_descent": registry.baseline_artifact["eval_gd_summary"],
    }


@router.get("/diagnostics")
def get_model_diagnostics() -> dict:
    if registry.model_metrics is None or registry.loss_history is None:
        raise HTTPException(status_code=503, detail="Model diagnostics artifacts not loaded.")
    baseline = registry.model_metrics["baseline"]
    advanced = registry.model_metrics.get("advanced", {"available": False})
    return {
        "model_version": registry.model_metrics["model_version"],
        "loss_history": registry.loss_history,
        "parity_samples": baseline.get("parity_samples", []),
        "residual_quantiles": baseline.get("residual_quantiles", {}),
        "model_comparison_held_out": baseline.get("model_comparison_held_out", {}),
        "cross_validation_5fold_train_only": baseline.get("cross_validation_5fold_train_only"),
        "grouped_model_validation": baseline.get("grouped_model_validation"),
        "naive_median_baseline": baseline.get("naive_median_baseline"),
        "advanced_diagnostics": {
            "available": advanced.get("available", False),
            "overfitting_diagnostics": advanced.get("overfitting_diagnostics"),
            "gini_feature_importance": advanced.get("gini_feature_importance", []),
            "permutation_importance": advanced.get("permutation_importance", []),
            "categories": (
                registry.advanced_artifact.get("categories", {})
                if registry.advanced_artifact
                else {}
            ),
            "defaults": (
                registry.advanced_artifact.get("defaults", {})
                if registry.advanced_artifact
                else {}
            ),
        },
    }
