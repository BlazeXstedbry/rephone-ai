"""RePhone AI FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    analytics,
    database,
    dataset,
    depreciation,
    experiments,
    fair_deal,
    health,
    marketplace,
    models,
    phones,
    prediction,
    retraining,
)
from app.config import get_cors_origins
from app.db.session import init_db
from app.ml.model_registry import registry


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    registry.load_all()
    yield


app = FastAPI(
    title="RePhone AI — Scientific Valuation API",
    description=(
        "FastAPI backend powering RePhone AI with analytical SciPy OLS (scipy.linalg.lstsq), "
        "manual NumPy Gradient Descent, Scikit-learn RandomForestRegressor, and Pandas dataset insights."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(database.router)
app.include_router(phones.router)
app.include_router(dataset.router)
app.include_router(models.router)
app.include_router(prediction.router)
app.include_router(analytics.router)
app.include_router(depreciation.router)
app.include_router(fair_deal.router)
app.include_router(experiments.router)
app.include_router(retraining.router)
app.include_router(marketplace.router)


@app.get("/")
def root() -> dict:
    return {
        "name": "RePhone AI — Scientific Valuation API",
        "docs": "/docs",
        "health": "/api/health",
    }
