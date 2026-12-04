"""Streaming, atomic, checksum-verified CSV downloader for RePhone AI."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any
import urllib.error
import urllib.request

import pandas as pd

from app.config import (
    BACKEND_ROOT,
    DATASET_METADATA_PATH,
    METADATA_DIR,
    PRIMARY_DATASET_LICENSE,
    PRIMARY_DATASET_REPO,
    PRIMARY_DATASET_URL,
    PRIMARY_RAW_CSV,
    RAW_DATA_DIR,
)

REQUIRED_COLUMNS = {"age_years", "storage_gb", "estimated_resale_price_inr"}


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_csv_file(path: Path) -> pd.DataFrame:
    """Verify file is non-empty, valid CSV, and contains expected baseline columns."""
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"CSV file is missing or empty: {path}")
    df = pd.read_csv(path, keep_default_na=False, na_values=["", "NA", "N/A", "null", "NULL", "NaN", "nan"])
    if df.empty:
        raise ValueError("CSV file contains zero rows.")
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"CSV file missing required baseline columns: {sorted(missing)}")
    return df


def download_csv_atomic(
    url: str = PRIMARY_DATASET_URL,
    dest_path: Path = PRIMARY_RAW_CSV,
    force: bool = False,
    timeout_seconds: int = 60,
    write_metadata: bool = True,
) -> dict[str, Any]:
    """Stream CSV to a .part temp file, validate CSV & schema, compute SHA-256, and rename atomically.

    Never overwrites an existing valid file unless force=True.
    """
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)

    downloaded_this_run = False
    http_status: int | None = None

    if not force and dest_path.is_file() and dest_path.stat().st_size > 0:
        # Validate existing file before skipping download
        df = verify_csv_file(dest_path)
    else:
        part_path = dest_path.with_suffix(dest_path.suffix + ".part")
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "RePhone-AI-DatasetDownloader/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                http_status = getattr(resp, "status", 200)
                if http_status != 200:
                    raise RuntimeError(f"Unexpected HTTP status {http_status} for {url}")
                with part_path.open("wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)

            df = verify_csv_file(part_path)
            os.replace(part_path, dest_path)
            downloaded_this_run = True
        except Exception:
            if part_path.exists():
                part_path.unlink(missing_ok=True)
            raise

    checksum = compute_file_sha256(dest_path)
    now_iso = datetime.now(timezone.utc).isoformat()

    rel_path = (
        str(dest_path.relative_to(BACKEND_ROOT))
        if dest_path.is_relative_to(BACKEND_ROOT)
        else str(dest_path)
    )
    metadata = {
        "dataset_id": "phones_primary_v1",
        "file_path": rel_path,
        "source_url": url,
        "repository_url": PRIMARY_DATASET_REPO,
        "license": PRIMARY_DATASET_LICENSE,
        "is_synthetic": True,
        "disclosure": (
            "Synthetic educational Indian smartphone dataset (not verified historical completed sales)."
        ),
        "downloaded_at_utc": now_iso,
        "downloaded_this_run": downloaded_this_run,
        "http_status": http_status,
        "file_size_bytes": dest_path.stat().st_size,
        "sha256": checksum,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
    }

    if write_metadata:
        DATASET_METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return metadata
