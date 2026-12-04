"""Depreciation service powered by saved baseline OLS and Gradient Descent artifacts."""

from __future__ import annotations

from typing import Any

from app.ml.prediction import compute_depreciation_scenarios
from app.services.valuation_service import resolve_baseline_artifact


def get_depreciation_projection(
    starting_age_years: float,
    storage_gb: float,
    selected_model: str = "ols",
    horizon_years: int = 3,
    phone_catalog_id: int | None = None,
    brand: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    artifact, cohort = resolve_baseline_artifact(
        phone_catalog_id=phone_catalog_id,
        brand=brand,
        model=model,
    )
    res = compute_depreciation_scenarios(
        starting_age_years=starting_age_years,
        storage_gb=storage_gb,
        selected_model=selected_model,
        baseline_artifact=artifact,
        horizon_years=horizon_years,
    )
    res["cohort"] = cohort
    return res
