"""Pure prediction helpers and tested normal business calculations (INR, Fair Deal, Depreciation)."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.config import FAIR_DEAL_TOLERANCE_PCT, MODEL_AGREEMENT_WARN_PCT
from app.ml.evaluation import EPSILON, compute_model_agreement
from app.ml.explainability import explain_linear_prediction


def round_inr_decimal(value: float) -> float:
    """Display-level money rounding using Python Decimal without prematurely rounding ML intermediates."""
    d = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(d)


def format_inr(value: float) -> str:
    """Format numeric INR value with Indian comma grouping (e.g., ₹24,500)."""
    rounded = Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    neg = rounded < 0
    s = str(abs(int(rounded)))
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ",".join(reversed(groups)) + "," + last3
    else:
        grouped = s
    return f"-₹{grouped}" if neg else f"₹{grouped}"


def apply_validation_error_range(
    predicted_price: float,
    residual_quantiles: dict[str, float],
) -> dict[str, Any]:
    """Apply empirical held-out residual quantiles to produce the estimated validation-error range."""
    low = max(0.0, float(predicted_price) + float(residual_quantiles["q_low_inr"]))
    high = max(low, float(predicted_price) + float(residual_quantiles["q_high_inr"]))
    return {
        "label": residual_quantiles.get("label", "Estimated validation-error range"),
        "lower_inr": round_inr_decimal(low),
        "upper_inr": round_inr_decimal(high),
        "lower_formatted": format_inr(low),
        "upper_formatted": format_inr(high),
        "q_low_offset_inr": float(residual_quantiles["q_low_inr"]),
        "q_high_offset_inr": float(residual_quantiles["q_high_inr"]),
    }


def predict_baseline_bundle(
    age_years: float,
    storage_gb: float,
    baseline_artifact: dict[str, Any],
) -> dict[str, Any]:
    """Run both saved SciPy OLS and NumPy GD models plus exact comparisons & explainability."""
    ols_model = baseline_artifact["ols_model"]
    gd_model = baseline_artifact["gd_model"]
    feature_ranges = baseline_artifact["feature_ranges"]
    residual_quantiles = baseline_artifact["residual_quantiles"]

    ols_pred = float(ols_model.predict_single(age_years, storage_gb))
    gd_pred = float(gd_model.predict_single(age_years, storage_gb))

    agreement = compute_model_agreement(
        ols_pred,
        gd_pred,
        warn_threshold_pct=MODEL_AGREEMENT_WARN_PCT,
    )

    comparison_mean = (ols_pred + gd_pred) / 2.0
    warnings: list[str] = []

    age_min = float(feature_ranges["age_years"]["min"])
    age_max = float(feature_ranges["age_years"]["max"])
    stor_min = float(feature_ranges["storage_gb"]["min"])
    stor_max = float(feature_ranges["storage_gb"]["max"])

    if age_years < age_min or age_years > age_max:
        warnings.append(
            f"Extrapolation warning: requested age ({age_years} yrs) lies outside observed training range "
            f"[{age_min}, {age_max}] years."
        )
    if storage_gb < stor_min or storage_gb > stor_max:
        warnings.append(
            f"Extrapolation warning: requested storage ({storage_gb} GB) lies outside observed training range "
            f"[{stor_min}, {stor_max}] GB."
        )
    if agreement["high_disagreement"]:
        warnings.append(
            f"High model disagreement ({agreement['percentage_difference']:.2f}%): do not treat the arithmetic mean "
            "as a reliable consensus estimate."
        )

    ols_explain = explain_linear_prediction(age_years, storage_gb, ols_model.raw_coefficients)
    gd_explain = explain_linear_prediction(age_years, storage_gb, gd_model.raw_coefficients)

    return {
        "inputs": {"age_years": float(age_years), "storage_gb": float(storage_gb)},
        "ols": {
            "predicted_price_inr": round_inr_decimal(ols_pred),
            "formatted_inr": format_inr(ols_pred),
            "equation": ols_model.to_summary_dict()["equation"],
            "raw_coefficients": ols_model.raw_coefficients,
            "explainability": ols_explain,
        },
        "gradient_descent": {
            "predicted_price_inr": round_inr_decimal(gd_pred),
            "formatted_inr": format_inr(gd_pred),
            "equation": gd_model.to_summary_dict()["equation"],
            "raw_coefficients": gd_model.raw_coefficients,
            "explainability": gd_explain,
        },
        "comparison": {
            "arithmetic_mean_inr": round_inr_decimal(comparison_mean),
            "arithmetic_mean_formatted": format_inr(comparison_mean),
            "label": "Arithmetic mean of SciPy OLS and NumPy Gradient Descent predictions (not a separate ensemble)",
            "agreement": agreement,
        },
        "validation_error_range": apply_validation_error_range(ols_pred, residual_quantiles["ols"]),
        "warnings": warnings,
        "dataset_disclosure": (
            "Trained on synthetic educational Indian smartphone records (Apache-2.0), not verified completed market sales."
        ),
    }


def evaluate_fair_deal(
    asking_price_inr: float,
    predicted_price_inr: float,
    tolerance_pct: float = FAIR_DEAL_TOLERANCE_PCT,
) -> dict[str, Any]:
    """Compare seller asking price against model predicted value with zero-denominator guard."""
    if predicted_price_inr <= EPSILON:
        raise ValueError("Predicted price must be strictly positive to evaluate a fair deal.")

    diff = float(asking_price_inr) - float(predicted_price_inr)
    pct_diff = (diff / float(predicted_price_inr)) * 100.0

    if pct_diff < -tolerance_pct:
        classification = "below_estimated_value"
        label = "Below estimated value"
        guidance = (
            f"Asking price is {format_inr(abs(diff))} ({abs(pct_diff):.1f}%) below the model estimate. "
            "Verify physical condition, battery health, and invoice; model estimates do not guarantee a bargain."
        )
    elif pct_diff > tolerance_pct:
        classification = "above_estimated_value"
        label = "Above estimated value"
        guidance = (
            f"Asking price is {format_inr(diff)} ({pct_diff:.1f}%) above the model estimate "
            f"(outside ±{tolerance_pct:.1f}% tolerance)."
        )
    else:
        classification = "close_to_estimated_value"
        label = "Close to estimated value"
        guidance = (
            f"Asking price is within ±{tolerance_pct:.1f}% of the model estimate "
            f"({diff:+,.0f} INR / {pct_diff:+.1f}%)."
        )

    return {
        "asking_price_inr": round_inr_decimal(asking_price_inr),
        "asking_price_formatted": format_inr(asking_price_inr),
        "predicted_price_inr": round_inr_decimal(predicted_price_inr),
        "predicted_price_formatted": format_inr(predicted_price_inr),
        "difference_inr": round_inr_decimal(diff),
        "difference_formatted": format_inr(diff),
        "percentage_difference": round(pct_diff, 2),
        "tolerance_pct": float(tolerance_pct),
        "classification": classification,
        "classification_label": label,
        "guidance": guidance,
    }


def compute_depreciation_scenarios(
    starting_age_years: float,
    storage_gb: float,
    selected_model: str,
    baseline_artifact: dict[str, Any],
    horizon_years: int = 3,
) -> dict[str, Any]:
    """Project age-based scenarios using the actual saved OLS and Gradient Descent models."""
    ols_model = baseline_artifact["ols_model"]
    gd_model = baseline_artifact["gd_model"]
    age_min = float(baseline_artifact["feature_ranges"]["age_years"]["min"])
    age_max = float(baseline_artifact["feature_ranges"]["age_years"]["max"])

    use_gd = selected_model.lower() in ("gd", "gradient_descent")
    active_model = gd_model if use_gd else ols_model
    active_name = "gradient_descent" if use_gd else "ols"

    base_ols = float(ols_model.predict_single(starting_age_years, storage_gb))
    base_gd = float(gd_model.predict_single(starting_age_years, storage_gb))
    base_price = base_gd if use_gd else base_ols
    warnings: list[str] = []

    scenarios: list[dict[str, Any]] = []
    ols_curve: list[dict[str, Any]] = []
    gd_curve: list[dict[str, Any]] = []
    future_ages: list[float] = []

    for offset in range(0, horizon_years + 1):
        target_age = round(float(starting_age_years) + float(offset), 2)
        future_ages.append(target_age)
        ols_p = float(ols_model.predict_single(target_age, storage_gb))
        gd_p = float(gd_model.predict_single(target_age, storage_gb))
        chosen_p = gd_p if use_gd else ols_p

        inr_change = chosen_p - base_price
        pct_change = (inr_change / max(abs(base_price), EPSILON)) * 100.0
        ols_inr_change = ols_p - base_ols
        ols_pct_change = (ols_inr_change / max(abs(base_ols), EPSILON)) * 100.0
        gd_inr_change = gd_p - base_gd
        gd_pct_change = (gd_inr_change / max(abs(base_gd), EPSILON)) * 100.0
        extrapolated = target_age < age_min or target_age > age_max

        if extrapolated:
            warnings.append(
                f"Age {target_age:g} yrs exceeds observed training range [{age_min:g}, {age_max:g}] yrs (extrapolation)."
            )

        scenarios.append(
            {
                "year_offset": offset,
                "label": "Current" if offset == 0 else f"+{offset} yr" if offset == 1 else f"+{offset} yrs",
                "age_years": target_age,
                "estimated_price_inr": round_inr_decimal(chosen_p),
                "formatted_inr": format_inr(chosen_p),
                "ols_price_inr": round_inr_decimal(ols_p),
                "ols_formatted_inr": format_inr(ols_p),
                "gd_price_inr": round_inr_decimal(gd_p),
                "gd_formatted_inr": format_inr(gd_p),
                "inr_change": round_inr_decimal(inr_change),
                "percentage_change": round(pct_change, 2),
                "ols_inr_change": round_inr_decimal(ols_inr_change),
                "ols_percentage_change": round(ols_pct_change, 2),
                "gd_inr_change": round_inr_decimal(gd_inr_change),
                "gd_percentage_change": round(gd_pct_change, 2),
                "extrapolated": extrapolated,
            }
        )
        ols_curve.append(
            {
                "age_years": target_age,
                "estimated_price_inr": round_inr_decimal(ols_p),
                "formatted_inr": format_inr(ols_p),
                "extrapolated": extrapolated,
            }
        )
        gd_curve.append(
            {
                "age_years": target_age,
                "estimated_price_inr": round_inr_decimal(gd_p),
                "formatted_inr": format_inr(gd_p),
                "extrapolated": extrapolated,
            }
        )

    return {
        "inputs": {
            "starting_age_years": float(starting_age_years),
            "age_years": float(starting_age_years),
            "additional_years": int(horizon_years),
            "storage_gb": float(storage_gb),
            "selected_model": active_name,
        },
        "supported_age_range": {"min": age_min, "max": age_max},
        "current_price_inr": scenarios[0]["estimated_price_inr"],
        "current_ols_price_inr": round_inr_decimal(base_ols),
        "current_gd_price_inr": round_inr_decimal(base_gd),
        "future_ages": future_ages,
        "ols_equation": ols_model.to_summary_dict()["equation"],
        "gd_equation": gd_model.to_summary_dict()["equation"],
        "scenarios": scenarios,
        "ols_curve": ols_curve,
        "gd_curve": gd_curve,
        "warnings": warnings,
        "scientific_limitation": (
            "Model-based linear age scenarios derived from synthetic educational training data, "
            "not guaranteed future market selling prices."
        ),
    }
