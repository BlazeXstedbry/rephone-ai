#!/usr/bin/env python3
"""Idempotent database seeder: ensures download, schema initialization, import, and catalog generation."""

from __future__ import annotations

import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import init_db
from app.services.dataset_download import download_csv_atomic
from app.services.dataset_import import import_primary_dataset
from app.services.phone_catalog_service import get_database_status


def seed_database() -> dict:
    download_meta = download_csv_atomic(force=False)
    init_db()
    import_result = import_primary_dataset()
    db_status = get_database_status()
    return {
        "download": {
            "file_path": download_meta["file_path"],
            "file_size_bytes": download_meta["file_size_bytes"],
            "sha256": download_meta["sha256"],
            "downloaded_this_run": download_meta["downloaded_this_run"],
        },
        "import": import_result,
        "database_status": db_status,
    }


if __name__ == "__main__":
    print(json.dumps(seed_database(), indent=2))
