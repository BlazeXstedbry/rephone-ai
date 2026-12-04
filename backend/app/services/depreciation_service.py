"""Depreciation service powered by saved baseline OLS and Gradient Descent artifacts."""

from __future__ import annotations

from typing import Any

from app.ml.model_registry import registry
from app.ml.prediction import compute_depreciation_scenarios


def get_depreciation_projection(
    starting_age_years: float,
    storage_gb: float,
    selected_model: str = "ols",
    horizon_years: int = 3,
) -> dict[str, Any]:
    if registry.baseline_artifact is None:
        raise RuntimeError("Baseline model artifact is not loaded.")
    return compute_depreciation_scenarios(
        starting_age_years=starting_age_years,
        storage_gb=storage_gb,
        selected_model=selected_model,
        baseline_artifact=registry.baseline_artifact,
        horizon_years=horizon_years,
    )
