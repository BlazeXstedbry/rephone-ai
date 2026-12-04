"""Rigorous Pandas + NumPy dataset validation and cleaning pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REQUIRED_BASELINE_COLUMNS = ["age_years", "storage_gb", "estimated_resale_price_inr"]

ALLOWED_CONDITIONS = {"Excellent", "Good", "Fair", "Poor", "Mint"}
INCOMPATIBLE_TARGET_COLUMNS = {"normalized_used_price", "log_price"}


@dataclass
class ValidationResult:
    cleaned_df: pd.DataFrame
    report: dict[str, Any]
    is_valid: bool
    errors: list[str]


def _coerce_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def validate_and_clean_dataframe(
    df: pd.DataFrame,
    save_cleaned_path: Path | None = None,
) -> ValidationResult:
    """Validate schema, types, ranges, duplicates, and outliers without blind deletion."""
    errors: list[str] = []
    cleaning_operations: list[str] = []

    if df is None or df.empty:
        return ValidationResult(
            cleaned_df=pd.DataFrame(),
            report={"original_rows": 0, "valid_rows": 0, "rejected_rows": 0},
            is_valid=False,
            errors=["Dataset is empty."],
        )

    cols = set(df.columns)
    # Reject incompatible log-transformed targets outright
    incompat = cols.intersection(INCOMPATIBLE_TARGET_COLUMNS)
    if incompat and "estimated_resale_price_inr" not in cols and "final_sale_price_inr" not in cols:
        errors.append(
            f"Incompatible target column(s) detected ({sorted(incompat)}). "
            "Log-transformed or non-INR prices cannot be merged into INR training."
        )
        return ValidationResult(
            cleaned_df=pd.DataFrame(),
            report={"original_rows": int(len(df)), "valid_rows": 0, "rejected_rows": int(len(df))},
            is_valid=False,
            errors=errors,
        )

    work = df.copy()

    # Support user-contributed template column mapping when price_type is verified
    if "final_sale_price_inr" in work.columns and "estimated_resale_price_inr" not in work.columns:
        work["estimated_resale_price_inr"] = work["final_sale_price_inr"]
        cleaning_operations.append("Mapped final_sale_price_inr -> estimated_resale_price_inr.")

    missing_required = [c for c in REQUIRED_BASELINE_COLUMNS if c not in work.columns]
    if missing_required:
        errors.append(f"Missing required column(s): {missing_required}")
        return ValidationResult(
            cleaned_df=pd.DataFrame(),
            report={
                "original_rows": int(len(work)),
                "valid_rows": 0,
                "rejected_rows": int(len(work)),
                "missing_required_columns": missing_required,
            },
            is_valid=False,
            errors=errors,
        )

    original_rows = int(len(work))
    missing_by_col = {col: int(work[col].isna().sum()) for col in work.columns}

    # Drop exact duplicates while logging count
    dup_mask = work.duplicated()
    duplicate_rows = int(dup_mask.sum())
    if duplicate_rows > 0:
        work = work.loc[~dup_mask].copy()
        cleaning_operations.append(f"Removed {duplicate_rows} exact duplicate row(s).")

    # Coerce numeric columns
    numeric_cols = [
        c
        for c in [
            "age_years",
            "storage_gb",
            "estimated_resale_price_inr",
            "launch_price_inr",
            "launch_year",
            "ram_gb",
            "display_hz",
            "battery_health_pct",
            "camera_mp",
        ]
        if c in work.columns
    ]

    invalid_by_col: dict[str, int] = {}
    valid_mask = pd.Series(True, index=work.index)
    excluded_reasons: dict[Any, list[tuple[str, str]]] = {idx: [] for idx in work.index}

    def _record_exclusion(mask: pd.Series, feature: str, reason: str) -> None:
        for idx in work.index[mask]:
            excluded_reasons[idx].append((feature, reason))

    for col in numeric_cols:
        coerced = _coerce_numeric(work[col])
        non_finite = coerced.isna() | ~np.isfinite(coerced.to_numpy(dtype=float, na_value=np.nan))
        if col in REQUIRED_BASELINE_COLUMNS:
            invalid_count = int(non_finite.sum())
            invalid_by_col[col] = invalid_count
            _record_exclusion(non_finite, col, f"Required baseline feature '{col}' is missing or non-numeric.")
            valid_mask &= ~non_finite
        else:
            # Optional numeric columns: flag non-finite as NaN for SimpleImputer, count invalid non-null coercions
            originally_present = work[col].notna()
            bad_parse = originally_present & non_finite
            invalid_by_col[col] = int(bad_parse.sum())
            coerced = coerced.where(~non_finite, np.nan)
        work[col] = coerced

    # Domain validity checks
    age_bad = (work["age_years"] < 0) | (work["age_years"] > 15)
    invalid_by_col["age_years"] = invalid_by_col.get("age_years", 0) + int((valid_mask & age_bad).sum())
    _record_exclusion(valid_mask & age_bad, "age_years", "age_years out of valid domain [0, 15].")
    valid_mask &= ~age_bad

    storage_bad = (work["storage_gb"] <= 0) | (work["storage_gb"] > 4096)
    invalid_by_col["storage_gb"] = invalid_by_col.get("storage_gb", 0) + int((valid_mask & storage_bad).sum())
    _record_exclusion(valid_mask & storage_bad, "storage_gb", "storage_gb out of valid domain (0, 4096].")
    valid_mask &= ~storage_bad

    price_bad = (work["estimated_resale_price_inr"] <= 0) | (work["estimated_resale_price_inr"] > 500000)
    invalid_by_col["estimated_resale_price_inr"] = invalid_by_col.get("estimated_resale_price_inr", 0) + int(
        (valid_mask & price_bad).sum()
    )
    _record_exclusion(
        valid_mask & price_bad,
        "estimated_resale_price_inr",
        "Target resale price must be in (0, 500000] INR and is never invented.",
    )
    valid_mask &= ~price_bad

    if "battery_health_pct" in work.columns:
        bat_present = work["battery_health_pct"].notna()
        bat_bad = bat_present & ((work["battery_health_pct"] < 1) | (work["battery_health_pct"] > 100))
        invalid_by_col["battery_health_pct"] = invalid_by_col.get("battery_health_pct", 0) + int((valid_mask & bat_bad).sum())
        _record_exclusion(valid_mask & bat_bad, "battery_health_pct", "battery_health_pct out of [1, 100].")
        valid_mask &= ~bat_bad

    if "launch_price_inr" in work.columns:
        lp_present = work["launch_price_inr"].notna()
        lp_bad = lp_present & ((work["launch_price_inr"] <= 0) | (work["launch_price_inr"] > 600000))
        invalid_by_col["launch_price_inr"] = invalid_by_col.get("launch_price_inr", 0) + int((valid_mask & lp_bad).sum())
        _record_exclusion(valid_mask & lp_bad, "launch_price_inr", "launch_price_inr out of (0, 600000].")
        valid_mask &= ~lp_bad

    if "condition" in work.columns:
        cond_present = work["condition"].notna()
        cond_bad = cond_present & (~work["condition"].astype(str).str.strip().isin(ALLOWED_CONDITIONS))
        invalid_by_col["condition"] = int((valid_mask & cond_bad).sum())
        _record_exclusion(valid_mask & cond_bad, "condition", "Unrecognized physical condition category.")
        valid_mask &= ~cond_bad

    if "price_type" in work.columns:
        pt_bad = work["price_type"].astype(str).str.lower().str.strip() == "asking_price"
        invalid_by_col["price_type"] = int((valid_mask & pt_bad).sum())
        _record_exclusion(valid_mask & pt_bad, "price_type", "Active asking prices cannot enter completed-sales training.")
        valid_mask &= ~pt_bad

    excluded_rows: list[dict[str, Any]] = []
    for idx in work.index[~valid_mask]:
        reasons = excluded_reasons.get(idx, [])
        first_feat, first_reason = reasons[0] if reasons else ("unknown", "Failed domain/type validation.")
        excluded_rows.append(
            {
                "row_identifier": int(idx) if isinstance(idx, (int, np.integer)) else str(idx),
                "missing_feature": first_feat,
                "reason": "; ".join(r for _, r in reasons) if reasons else first_reason,
            }
        )

    cleaned_df = work.loc[valid_mask].reset_index(drop=True)
    rejected_domain = int((~valid_mask).sum())
    if rejected_domain > 0:
        cleaning_operations.append(f"Rejected {rejected_domain} row(s) failing type/domain validity checks.")

    # Investigate outliers using IQR (flagged & documented, NOT blindly removed)
    outlier_counts: dict[str, int] = {}
    for col in ["estimated_resale_price_inr", "age_years", "storage_gb"]:
        if col in cleaned_df.columns and len(cleaned_df) >= 4:
            q1 = float(cleaned_df[col].quantile(0.25))
            q3 = float(cleaned_df[col].quantile(0.75))
            iqr = q3 - q1
            if iqr > 0:
                lower = q1 - 1.5 * iqr
                upper = q3 + 1.5 * iqr
                outlier_counts[col] = int(((cleaned_df[col] < lower) | (cleaned_df[col] > upper)).sum())
            else:
                outlier_counts[col] = 0

    cleaning_operations.append(
        "Outliers quantified via 1.5x IQR rule and retained for full distribution fidelity (no blind outlier deletion)."
    )

    if save_cleaned_path is not None and not cleaned_df.empty:
        save_cleaned_path.parent.mkdir(parents=True, exist_ok=True)
        cleaned_df.to_csv(save_cleaned_path, index=False)
        cleaning_operations.append(f"Saved cleaned dataset to {save_cleaned_path.name}.")

    valid_rows = int(len(cleaned_df))
    rejected_rows = original_rows - valid_rows

    if valid_rows < 10:
        errors.append(f"Insufficient valid rows after cleaning ({valid_rows} < 10 minimum).")

    report = {
        "original_rows": original_rows,
        "valid_rows": valid_rows,
        "rejected_rows": rejected_rows,
        "duplicate_rows": duplicate_rows,
        "missing_values_by_column": missing_by_col,
        "invalid_values_by_column": invalid_by_col,
        "outlier_counts_iqr_retained": outlier_counts,
        "excluded_count": len(excluded_rows),
        "excluded_rows": excluded_rows[:100],
        "final_training_rows": valid_rows,
        "columns": list(cleaned_df.columns),
        "cleaning_operations": cleaning_operations,
        "feature_ranges": {
            "age_years": {
                "min": float(cleaned_df["age_years"].min()) if valid_rows else None,
                "max": float(cleaned_df["age_years"].max()) if valid_rows else None,
            },
            "storage_gb": {
                "min": float(cleaned_df["storage_gb"].min()) if valid_rows else None,
                "max": float(cleaned_df["storage_gb"].max()) if valid_rows else None,
            },
            "estimated_resale_price_inr": {
                "min": float(cleaned_df["estimated_resale_price_inr"].min()) if valid_rows else None,
                "max": float(cleaned_df["estimated_resale_price_inr"].max()) if valid_rows else None,
            },
        },
    }

    return ValidationResult(
        cleaned_df=cleaned_df,
        report=report,
        is_valid=len(errors) == 0,
        errors=errors,
    )
