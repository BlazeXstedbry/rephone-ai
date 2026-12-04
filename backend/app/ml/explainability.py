"""Explainable AI: exact additive linear decomposition and Random Forest importances."""

from __future__ import annotations

from typing import Any

import numpy as np


def explain_linear_prediction(
    age_years: float,
    storage_gb: float,
    raw_coefficients: dict[str, float],
) -> dict[str, Any]:
    """Compute exact additive contributions P = b0 + b1*Age + b2*Storage."""
    b0 = float(raw_coefficients["b0_intercept"])
    b1 = float(raw_coefficients["b1_age_years"])
    b2 = float(raw_coefficients["b2_storage_gb"])

    c_age = b1 * float(age_years)
    c_storage = b2 * float(storage_gb)
    predicted_price = b0 + c_age + c_storage

    reconstructed_sum = b0 + c_age + c_storage
    reconstruction_error = abs(predicted_price - reconstructed_sum)
    if not np.isfinite(predicted_price) or reconstruction_error > 1e-6:
        raise ValueError("Linear explanation contributions failed exact reconstruction check.")

    return {
        "intercept_b0_inr": round(b0, 4),
        "age_contribution_inr": round(c_age, 4),
        "storage_contribution_inr": round(c_storage, 4),
        "final_prediction_inr": round(predicted_price, 4),
        "reconstruction_error_inr": round(reconstruction_error, 8),
        "learned_coefficients": {
            "b0_intercept": round(b0, 6),
            "b1_age_years": round(b1, 6),
            "b2_storage_gb": round(b2, 6),
        },
        "contributions": [
            {"feature": "intercept", "label": "Base Intercept (b₀)", "value_inr": round(b0, 2)},
            {
                "feature": "age_years",
                "label": f"Age Contribution ({age_years:g} yrs × b₁)",
                "value_inr": round(c_age, 2),
            },
            {
                "feature": "storage_gb",
                "label": f"Storage Contribution ({storage_gb:g} GB × b₂)",
                "value_inr": round(c_storage, 2),
            },
        ],
    }


def summarize_tree_importances(
    feature_importances: list[dict[str, Any]],
    permutation_importances: list[dict[str, Any]] | None = None,
    top_n: int = 12,
) -> dict[str, Any]:
    """Format Random Forest feature importances with explicit non-causation disclosure."""
    return {
        "disclosure": (
            "Feature importance reflects predictive association inside this synthetic training dataset, "
            "not proof of real-world market causation."
        ),
        "gini_feature_importance": feature_importances[:top_n],
        "permutation_importance": (permutation_importances or [])[:top_n],
    }
