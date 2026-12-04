"""Pydantic schemas for advanced multi-feature smartphone valuation."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AdvancedPhoneRequest(BaseModel):
    brand: str | None = None
    model: str | None = None
    launch_price_inr: float | None = Field(default=None, gt=0.0, le=600000.0)
    launch_year: int | None = Field(default=None, ge=2015, le=2030)
    age_years: float = Field(..., ge=0.0, le=15.0)
    city: str | None = None
    seller_type: str | None = None
    ram_gb: float | None = Field(default=None, gt=0.0, le=64.0)
    storage_gb: float = Field(..., gt=0.0, le=4096.0)
    processor: str | None = None
    display_hz: float | None = Field(default=None, gt=0.0, le=240.0)
    battery_health_pct: float | None = Field(default=None, ge=1.0, le=100.0)
    camera_mp: float | None = Field(default=None, gt=0.0, le=500.0)
    condition: str | None = None
    screen_crack: str | None = None
    scratches: str | None = None
    box: str | None = None
    charger: str | None = None
    invoice: str | None = None
    warranty: str | None = None
    network: str | None = None
    repair_history: str | None = None
