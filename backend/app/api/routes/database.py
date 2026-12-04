"""Database status endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services.phone_catalog_service import get_database_status

router = APIRouter(prefix="/api/database", tags=["Database"])


@router.get("/status")
def database_status() -> dict:
    try:
        return get_database_status()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
