#!/usr/bin/env python3
"""CLI wrapper to run the idempotent dataset importer."""

from __future__ import annotations

import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.dataset_import import import_primary_dataset

if __name__ == "__main__":
    print(json.dumps(import_primary_dataset(), indent=2))
