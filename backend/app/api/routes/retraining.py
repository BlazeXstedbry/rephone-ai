"""Model Retraining, controlled candidate promotion, and training history routes."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.ml.model_registry import registry
from app.schemas.training import PromoteCandidateRequest
from app.services.retraining_service import promote_candidate, train_candidate_from_csv

router = APIRouter(prefix="/api", tags=["Retraining"])


@router.post("/retrain")
async def post_retrain(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    try:
        return train_candidate_from_csv(file.filename or "upload.csv", raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Candidate training failed: {exc}") from exc


@router.post("/retrain/promote")
def post_retrain_promote(req: PromoteCandidateRequest) -> dict:
    try:
        return promote_candidate(req.candidate_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/training/history")
def get_training_history() -> dict:
    history = registry.get_training_history()
    return {
        "active_model_version": (
            registry.baseline_artifact.get("model_version")
            if registry.baseline_artifact
            else None
        ),
        "pending_candidates": list(registry.candidates.keys()),
        "history": list(reversed(history)),
    }
