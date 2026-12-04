"""Pydantic schemas for baseline prediction, fair deal, depreciation, and math experiments."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class BasicPredictionRequest(BaseModel):
    age_years: float = Field(..., ge=0.0, le=15.0, description="Device age in years")
    storage_gb: float = Field(..., gt=0.0, le=4096.0, description="Internal storage in GB")
    phone_catalog_id: int | None = Field(default=None, ge=1, description="Optional selected catalog phone ID for DB cohort fitting")
    brand: str | None = Field(default=None, max_length=80, description="Optional selected phone brand for DB cohort fitting")
    model: str | None = Field(default=None, max_length=120, description="Optional selected phone model for DB cohort fitting")


class DepreciationRequest(BaseModel):
    starting_age_years: float | None = Field(default=None, ge=0.0, le=12.0, description="Current age in years")
    age_years: float | None = Field(default=None, ge=0.0, le=12.0, description="Alias for starting_age_years")
    storage_gb: float = Field(..., gt=0.0, le=4096.0, description="Internal storage in GB")
    selected_model: str = Field(default="ols", pattern="^(ols|gd|gradient_descent)$")
    horizon_years: int | None = Field(default=None, ge=1, le=8)
    additional_years: int | None = Field(default=None, ge=1, le=8, description="Alias for horizon_years")
    phone_catalog_id: int | None = Field(default=None, ge=1, description="Optional selected catalog phone ID")
    brand: str | None = Field(default=None, max_length=80, description="Optional selected phone brand")
    model: str | None = Field(default=None, max_length=120, description="Optional selected phone model")

    @model_validator(mode="after")
    def _normalize_aliases(self) -> "DepreciationRequest":
        if self.starting_age_years is None:
            self.starting_age_years = self.age_years if self.age_years is not None else 2.0
        if self.horizon_years is None:
            self.horizon_years = self.additional_years if self.additional_years is not None else 3
        return self


class FairDealRequest(BaseModel):
    asking_price_inr: float = Field(..., gt=0.0, le=500000.0, description="Seller asking price in INR")
    age_years: float = Field(..., ge=0.0, le=15.0)
    storage_gb: float = Field(..., gt=0.0, le=4096.0)
    selected_model: str = Field(default="ols", pattern="^(ols|gd|gradient_descent)$")
    tolerance_pct: float = Field(default=7.5, gt=0.0, le=50.0)


class MathExperimentRequest(BaseModel):
    learning_rate: float = Field(default=0.05, gt=0.0, le=5.0)
    iterations: int = Field(default=500, ge=1, le=10000)
    age_years: float = Field(default=2.0, ge=0.0, le=15.0)
    storage_gb: float = Field(default=128.0, gt=0.0, le=4096.0)
    init_beta0: float = Field(default=0.0, ge=-20.0, le=20.0)
    init_beta1: float = Field(default=0.0, ge=-20.0, le=20.0)
    init_beta2: float = Field(default=0.0, ge=-20.0, le=20.0)
    initial_intercept_inr: float | None = Field(default=None, ge=-200000.0, le=300000.0)
    initial_age_coeff_inr: float | None = Field(default=None, ge=-50000.0, le=50000.0)
    initial_storage_coeff_inr: float | None = Field(default=None, ge=-2000.0, le=2000.0)


class SaveValuationRequest(BaseModel):
    phone_catalog_id: int | None = None
    brand: str | None = None
    model: str | None = None
    age_years: float = Field(..., ge=0.0, le=15.0)
    storage_gb: float = Field(..., gt=0.0, le=4096.0)
    ram_gb: float | None = Field(default=None, gt=0.0, le=64.0)
    condition: str | None = None
    battery_health_pct: float | None = Field(default=None, ge=1.0, le=100.0)
    asking_price_inr: float | None = Field(default=None, gt=0.0, le=500000.0)
    scipy_ols_prediction: float
    numpy_gd_prediction: float
    comparison_estimate: float
    advanced_prediction: float | None = None
    model_version: str = Field(default="v1.0.0", max_length=64)
