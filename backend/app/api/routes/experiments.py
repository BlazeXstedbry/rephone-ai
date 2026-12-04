"""Mathematical Playground route for isolated Gradient Descent experiments."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.prediction import MathExperimentRequest
from app.services.valuation_service import run_math_experiment

router = APIRouter(prefix="/api/math", tags=["Mathematical Playground"])


@router.post("/experiment")
def post_math_experiment(req: MathExperimentRequest) -> dict:
    try:
        return run_math_experiment(
            learning_rate=req.learning_rate,
            iterations=req.iterations,
            age_years=req.age_years,
            storage_gb=req.storage_gb,
            init_beta0=req.init_beta0,
            init_beta1=req.init_beta1,
            init_beta2=req.init_beta2,
            initial_intercept_inr=req.initial_intercept_inr,
            initial_age_coeff_inr=req.initial_age_coeff_inr,
            initial_storage_coeff_inr=req.initial_storage_coeff_inr,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
