"""Health check endpoint detecting missing datasets or model artifacts."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import PRIMARY_RAW_CSV
from app.ml.model_registry import registry

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health")
def get_health() -> dict:
    status = registry.health_status()
    raw_exists = PRIMARY_RAW_CSV.is_file()
    ready = raw_exists and status["baseline_model_loaded"] and status["metrics_loaded"]
    return {
        "status": "ok" if ready else "degraded",
        "ready": ready,
        "primary_raw_csv_exists": raw_exists,
        **status,
    }
