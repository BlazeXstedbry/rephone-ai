"""Tests for CSV loading, data validation, cleaning, and adapter compatibility."""

from __future__ import annotations

import pandas as pd

from app.config import PRIMARY_RAW_CSV
from app.ml.data_loader import (
    EXTERNAL_NORMALIZED_BENCHMARK_ADAPTER,
    PRIMARY_INR_ADAPTER,
    check_adapter_merge_compatibility,
    load_primary_dataset,
)
from app.ml.validation import validate_and_clean_dataframe


def test_primary_csv_loads_with_none_preserved() -> None:
    df = load_primary_dataset(PRIMARY_RAW_CSV)
    assert len(df) == 3000
    assert {"age_years", "storage_gb", "estimated_resale_price_inr"}.issubset(df.columns)
    assert "None" in set(df["scratches"].unique())
    assert "None" in set(df["repair_history"].unique())


def test_validation_rejects_bad_rows_and_duplicates() -> None:
    rows = [
        {"age_years": 1, "storage_gb": 128, "estimated_resale_price_inr": 25000, "battery_health_pct": 90, "condition": "Good"},
        {"age_years": 1, "storage_gb": 128, "estimated_resale_price_inr": 25000, "battery_health_pct": 90, "condition": "Good"},  # duplicate
        {"age_years": -2, "storage_gb": 128, "estimated_resale_price_inr": 20000, "battery_health_pct": 85, "condition": "Good"},  # negative age
        {"age_years": 2, "storage_gb": 0, "estimated_resale_price_inr": 18000, "battery_health_pct": 85, "condition": "Good"},  # zero storage
        {"age_years": 2, "storage_gb": 128, "estimated_resale_price_inr": -500, "battery_health_pct": 85, "condition": "Good"},  # negative price
        {"age_years": 2, "storage_gb": 128, "estimated_resale_price_inr": 22000, "battery_health_pct": 140, "condition": "Good"},  # invalid battery
        {"age_years": 2, "storage_gb": 128, "estimated_resale_price_inr": 22000, "battery_health_pct": 85, "condition": "BrokenBeyondBelief"},  # invalid condition
    ]
    # Add 10 valid rows so minimum valid row threshold passes
    for i in range(10):
        rows.append(
            {"age_years": 0.5 + i * 0.3, "storage_gb": 128, "estimated_resale_price_inr": 28000 - i * 1000, "battery_health_pct": 88, "condition": "Excellent"}
        )

    res = validate_and_clean_dataframe(pd.DataFrame(rows))
    assert res.is_valid is True
    assert res.report["duplicate_rows"] == 1
    assert res.report["valid_rows"] == 11
    assert res.report["rejected_rows"] == 6


def test_validation_rejects_incompatible_log_price_dataset() -> None:
    df = pd.DataFrame(
        {
            "days_used": [365, 730],
            "internal_memory": [64, 128],
            "normalized_used_price": [4.1, 4.5],
        }
    )
    res = validate_and_clean_dataframe(df)
    assert res.is_valid is False
    assert any("Incompatible target" in e for e in res.errors)


def test_adapter_compatibility_blocks_external_normalized_benchmark() -> None:
    ok_primary, _ = check_adapter_merge_compatibility(PRIMARY_INR_ADAPTER)
    ok_ext, msg = check_adapter_merge_compatibility(EXTERNAL_NORMALIZED_BENCHMARK_ADAPTER)
    assert ok_primary is True
    assert ok_ext is False
    assert "cannot be merged" in msg
