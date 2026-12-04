#!/usr/bin/env python3
"""CLI wrapper to download and verify the primary RePhone AI dataset."""

from __future__ import annotations

import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.dataset_download import download_csv_atomic


def download_primary_dataset(force: bool = False) -> dict:
    return download_csv_atomic(force=force)


if __name__ == "__main__":
    meta = download_primary_dataset(force="--force" in sys.argv)
    print(json.dumps(meta, indent=2))
