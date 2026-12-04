"""Centralized configuration and filesystem paths for RePhone AI backend."""

from __future__ import annotations

import os
from pathlib import Path
import shutil

BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent

DATA_DIR = BACKEND_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
EXTERNAL_DATA_DIR = DATA_DIR / "external"
USER_CONTRIBUTED_DIR = DATA_DIR / "user_contributed"

PRIMARY_RAW_CSV = RAW_DATA_DIR / "phones_primary.csv"
PRIMARY_CLEAN_CSV = PROCESSED_DATA_DIR / "phones_cleaned.csv"
SQLITE_DB_PATH = DATA_DIR / "rephone.db"


def get_database_url() -> str:
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        # Normalize legacy postgres:// URLs for SQLAlchemy 2.x compatibility
        if env_url.startswith("postgres://"):
            return env_url.replace("postgres://", "postgresql://", 1)
        return env_url
    if os.getenv("VERCEL"):
        tmp_db = Path("/tmp/rephone.db")
        if not tmp_db.exists() and SQLITE_DB_PATH.is_file():
            shutil.copy2(SQLITE_DB_PATH, tmp_db)
        return f"sqlite:///{tmp_db}"
    return f"sqlite:///{SQLITE_DB_PATH}"

ARTIFACTS_DIR = BACKEND_ROOT / "artifacts"
MODELS_DIR = ARTIFACTS_DIR / "models"
METRICS_DIR = ARTIFACTS_DIR / "metrics"
METADATA_DIR = ARTIFACTS_DIR / "metadata"

BASELINE_MODEL_PATH = MODELS_DIR / "baseline_models.joblib"
ADVANCED_MODEL_PATH = MODELS_DIR / "advanced_model.joblib"
METRICS_PATH = METRICS_DIR / "model_metrics.json"
TRAINING_METADATA_PATH = METADATA_DIR / "training_metadata.json"
DATASET_METADATA_PATH = METADATA_DIR / "dataset_metadata.json"
LOSS_HISTORY_PATH = METADATA_DIR / "loss_history.json"
TRAINING_HISTORY_PATH = METADATA_DIR / "training_history.json"
QUALITY_REPORT_PATH = METADATA_DIR / "quality_report.json"

PRIMARY_DATASET_URL = (
    "https://huggingface.co/datasets/KumarXAI/used-smartphone-price-3000/"
    "resolve/main/used_smartphone_price_dataset_3000.csv"
)
PRIMARY_DATASET_REPO = "https://huggingface.co/datasets/KumarXAI/used-smartphone-price-3000"
PRIMARY_DATASET_LICENSE = "Apache-2.0 (as stated on Hugging Face dataset card)"

SECONDARY_BENCHMARK_REPO = "https://github.com/discortx/used-smartphone-price"

DEFAULT_CORS_ORIGINS = [
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:4174",
    "http://127.0.0.1:4174",
]


def get_cors_origins() -> list[str]:
    raw = os.getenv("REPHONE_CORS_ORIGINS", "")
    origins = [o.strip() for o in raw.split(",") if o.strip()] if raw.strip() else list(DEFAULT_CORS_ORIGINS)
    for vercel_env in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        host = os.getenv(vercel_env, "").strip().removeprefix("https://").removeprefix("http://")
        if host:
            origin = f"https://{host}"
            if origin not in origins:
                origins.append(origin)
    return origins


FAIR_DEAL_TOLERANCE_PCT = float(os.getenv("REPHONE_FAIR_DEAL_TOLERANCE_PCT", "7.5"))
MODEL_AGREEMENT_WARN_PCT = float(os.getenv("REPHONE_AGREEMENT_WARN_PCT", "5.0"))
RANDOM_SEED = 42
TEST_SIZE = 0.20
GD_DEFAULT_LR = 0.05
GD_DEFAULT_ITERATIONS = 5000
