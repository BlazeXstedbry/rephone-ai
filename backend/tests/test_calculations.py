"""Tests for exact mathematical calculations: explainability, Fair Deal, intervals, INR, depreciation."""

from __future__ import annotations

import pytest

from app.ml.evaluation import compute_model_agreement
from app.ml.explainability import explain_linear_prediction
from app.ml.model_registry import ModelRegistry
from app.ml.prediction import (
    apply_validation_error_range,
    compute_depreciation_scenarios,
    evaluate_fair_deal,
    format_inr,
)


def test_explainability_contributions_sum_to_prediction() -> None:
    coeffs = {"b0_intercept": 30898.0, "b1_age_years": -4137.7, "b2_storage_gb": -0.32}
    exp = explain_linear_prediction(2.0, 128.0, coeffs)
    total = exp["intercept_b0_inr"] + exp["age_contribution_inr"] + exp["storage_contribution_inr"]
    assert abs(total - exp["final_prediction_inr"]) < 1e-6
    assert exp["reconstruction_error_inr"] == 0.0


def test_fair_deal_classifications_and_zero_denominator_guard() -> None:
    below = evaluate_fair_deal(18000, 22582, tolerance_pct=7.5)
    assert below["classification"] == "below_estimated_value"
    assert below["difference_inr"] < 0

    close = evaluate_fair_deal(23000, 22582, tolerance_pct=7.5)
    assert close["classification"] == "close_to_estimated_value"

    above = evaluate_fair_deal(29000, 22582, tolerance_pct=7.5)
    assert above["classification"] == "above_estimated_value"
    assert above["difference_inr"] > 0

    with pytest.raises(ValueError):
        evaluate_fair_deal(10000, 0.0)


def test_model_agreement_threshold_and_zero_guard() -> None:
    aligned = compute_model_agreement(22582.04, 22582.02, warn_threshold_pct=5.0)
    assert aligned["high_disagreement"] is False
    assert aligned["status"] == "exact_alignment"

    diverged = compute_model_agreement(20000.0, 25000.0, warn_threshold_pct=5.0)
    assert diverged["high_disagreement"] is True
    assert diverged["status"] == "high_disagreement_warning"

    zero_safe = compute_model_agreement(0.0, 0.0)
    assert zero_safe["absolute_difference_inr"] == 0.0


def test_inr_indian_grouping_format() -> None:
    assert format_inr(22582.04) == "₹22,582"
    assert format_inr(1234567) == "₹12,34,567"
    assert format_inr(-8275.4) == "-₹8,275"


def test_validation_error_range_and_depreciation_extrapolation() -> None:
    vr = apply_validation_error_range(22582.0, {"q_low_inr": -10000.0, "q_high_inr": 12000.0})
    assert vr["lower_inr"] == 12582.0
    assert vr["upper_inr"] == 34582.0

    reg = ModelRegistry()
    reg.load_all()
    dep = compute_depreciation_scenarios(4.0, 128.0, "ols", reg.baseline_artifact, horizon_years=3)
    assert len(dep["scenarios"]) == 4
    assert any(sc["extrapolated"] for sc in dep["scenarios"])
    assert len(dep["warnings"]) >= 1
