"""Prediction and batch history response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from .score import ReasonCode


class PredictionHistoryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    source: Literal["single", "compare", "batch"]
    variant: Literal["standard", "thin_file"]
    default_probability: float
    decision_threshold: float
    prediction: Literal[0, 1]
    version: str
    created_at: datetime


class PredictionHistoryDetail(PredictionHistoryItem):
    reasons: list[ReasonCode]


class PredictionHistoryPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PredictionHistoryItem]
    page: int
    page_size: int
    total: int
    total_pages: int


class BatchHistoryDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    status: Literal["queued", "running", "completed", "failed"]
    total_count: int
    success_count: int
    failure_count: int
    created_at: datetime
    completed_at: datetime | None
    predictions: list[PredictionHistoryDetail]
