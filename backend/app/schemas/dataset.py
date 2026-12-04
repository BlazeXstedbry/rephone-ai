"""Pydantic schemas for dataset queries."""

from __future__ import annotations

from pydantic import BaseModel


class DatasetSummaryResponse(BaseModel):
    dataset_id: str
    row_count: int
    column_count: int
    is_synthetic: bool
    disclosure: str
    license: str
    source_url: str
