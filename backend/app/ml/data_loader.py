"""Extensible dataset ingestion & source-adapter registry for RePhone AI."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import (
    PRIMARY_DATASET_LICENSE,
    PRIMARY_DATASET_REPO,
    PRIMARY_DATASET_URL,
    PRIMARY_RAW_CSV,
    SECONDARY_BENCHMARK_REPO,
)

# Explicit NA strings that preserve literal category "None" (e.g. scratches="None", repair_history="None")
EXPLICIT_NA_VALUES = ["", "NA", "N/A", "na", "n/a", "null", "NULL", "NaN", "nan", "-"]


@dataclass(frozen=True)
class DatasetAdapter:
    """Metadata and schema contract for an external or local dataset source."""

    adapter_id: str
    source_name: str
    source_url: str
    license_name: str
    currency: str
    target_column: str
    target_semantics: str
    is_synthetic: bool
    compatible_with_inr_training: bool
    feature_mapping: dict[str, str]
    missing_data_policy: str
    transformation_history: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "adapter_id": self.adapter_id,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "license_name": self.license_name,
            "currency": self.currency,
            "target_column": self.target_column,
            "target_semantics": self.target_semantics,
            "is_synthetic": self.is_synthetic,
            "compatible_with_inr_training": self.compatible_with_inr_training,
            "feature_mapping": self.feature_mapping,
            "missing_data_policy": self.missing_data_policy,
            "transformation_history": self.transformation_history,
        }


PRIMARY_INR_ADAPTER = DatasetAdapter(
    adapter_id="primary_inr_synthetic_3000",
    source_name="KumarXAI Used Smartphone Price 3000 (Hugging Face)",
    source_url=PRIMARY_DATASET_URL,
    license_name=PRIMARY_DATASET_LICENSE,
    currency="INR",
    target_column="estimated_resale_price_inr",
    target_semantics="Synthetic educational estimated resale price in Indian Rupees (not verified completed sales).",
    is_synthetic=True,
    compatible_with_inr_training=True,
    feature_mapping={
        "age_years": "age_years",
        "storage_gb": "storage_gb",
        "estimated_resale_price_inr": "estimated_resale_price_inr",
    },
    missing_data_policy="Preserve literal 'None' in scratches/repair_history; reject rows missing core baseline columns.",
    transformation_history=[
        f"Downloaded raw CSV from {PRIMARY_DATASET_REPO}",
        "Loaded with keep_default_na=False and explicit NA markers so 'None' categories remain intact.",
    ],
)

USER_SALES_ADAPTER = DatasetAdapter(
    adapter_id="user_contributed_completed_sales_inr",
    source_name="User-Contributed Verified Completed Sales",
    source_url="local:backend/data/user_contributed/sales_template.csv",
    license_name="User-verified (recorded per row in source_license)",
    currency="INR",
    target_column="final_sale_price_inr",
    target_semantics="Verified completed transaction price in INR (excludes asking prices).",
    is_synthetic=False,
    compatible_with_inr_training=True,
    feature_mapping={
        "age_years": "age_years",
        "storage_gb": "storage_gb",
        "final_sale_price_inr": "estimated_resale_price_inr",
    },
    missing_data_policy="Reject missing price/age/storage, non-completed price_type, or missing source_license.",
    transformation_history=["Maps final_sale_price_inr -> estimated_resale_price_inr only when price_type=='completed_sale'."],
)

EXTERNAL_NORMALIZED_BENCHMARK_ADAPTER = DatasetAdapter(
    adapter_id="external_discortx_normalized_benchmark",
    source_name="Used Phones & Tablets Pricing (discortx / ReCell / Kaggle)",
    source_url=SECONDARY_BENCHMARK_REPO,
    license_name="CC0-1.0 Public Domain (upstream Kaggle/HF mirror)",
    currency="UNKNOWN_LOG_NORMALIZED",
    target_column="normalized_used_price",
    target_semantics="Natural-log transformed used price in unspecified base currency. Incompatible with raw INR.",
    is_synthetic=False,
    compatible_with_inr_training=False,
    feature_mapping={
        "days_used": "age_years (days_used / 365.25)",
        "internal_memory": "storage_gb",
        "normalized_used_price": "INCOMPATIBLE_TARGET",
    },
    missing_data_policy="Isolated experimental benchmark only; blocked from merging into INR training corpus.",
    transformation_history=["Investigated and quarantined due to non-reversible/unspecified-currency log target."],
)

ADAPTER_REGISTRY: dict[str, DatasetAdapter] = {
    PRIMARY_INR_ADAPTER.adapter_id: PRIMARY_INR_ADAPTER,
    USER_SALES_ADAPTER.adapter_id: USER_SALES_ADAPTER,
    EXTERNAL_NORMALIZED_BENCHMARK_ADAPTER.adapter_id: EXTERNAL_NORMALIZED_BENCHMARK_ADAPTER,
}


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_csv_safe(path: Path) -> pd.DataFrame:
    """Read CSV safely while preserving literal 'None' strings as valid categories."""
    if not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")
    return pd.read_csv(path, keep_default_na=False, na_values=EXPLICIT_NA_VALUES)


def load_primary_dataset(path: Path = PRIMARY_RAW_CSV) -> pd.DataFrame:
    """Load the primary Indian INR smartphone dataset."""
    return load_csv_safe(path)


def check_adapter_merge_compatibility(adapter: DatasetAdapter) -> tuple[bool, str]:
    """Ensure incompatible sources (e.g. log-transformed non-INR targets) are never merged."""
    if not adapter.compatible_with_inr_training:
        return (
            False,
            f"Adapter '{adapter.adapter_id}' cannot be merged into INR training: "
            f"currency={adapter.currency}, semantics={adapter.target_semantics}",
        )
    if adapter.currency != "INR":
        return False, f"Currency mismatch: expected INR, got {adapter.currency}"
    return True, "Compatible INR dataset."
