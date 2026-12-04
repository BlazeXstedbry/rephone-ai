"""Pydantic schemas for candidate model retraining and promotion."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PromoteCandidateRequest(BaseModel):
    candidate_id: str = Field(..., min_length=3, max_length=128)
