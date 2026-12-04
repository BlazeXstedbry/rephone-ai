#!/usr/bin/env python3
"""Validate and clean the primary dataset and persist the quality report."""

from __future__ import annotations

import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import PRIMARY_CLEAN_CSV, PRIMARY_RAW_CSV, QUALITY_REPORT_PATH
from app.ml.data_loader import load_primary_dataset
from app.ml.model_registry import atomic_write_json
from app.ml.validation import validate_and_clean_dataframe


def main() -> int:
    df = load_primary_dataset(PRIMARY_RAW_CSV)
    result = validate_and_clean_dataframe(df, save_cleaned_path=PRIMARY_CLEAN_CSV)
    atomic_write_json(QUALITY_REPORT_PATH, result.report)
    print(json.dumps(result.report, indent=2))
    if not result.is_valid:
        print("VALIDATION ERRORS:", result.errors, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
