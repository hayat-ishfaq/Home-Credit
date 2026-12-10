"""Cost and decision-threshold settings schemas."""

from datetime import datetime
from uuid import UUID

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CostSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cost_ratio: float = Field(gt=0, allow_inf_nan=False)
    threshold: float = Field(ge=0, le=1, allow_inf_nan=False)


class CostSettingsResponse(CostSettingsUpdate):
    version: int
    updated_by_user_id: UUID | None
    updated_at: datetime | None


class CostThresholdPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: float = Field(ge=0, le=1, allow_inf_nan=False)
    tn: int = Field(ge=0)
    fp: int = Field(ge=0)
    fn: int = Field(ge=0)
    tp: int = Field(ge=0)


class CostThresholdAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: Literal["standard", "thin_file"]
    holdout_rows: int = Field(gt=0)
    created_at_utc: datetime
    cost_assumption: str = Field(min_length=1)
    points: list[CostThresholdPoint] = Field(min_length=1)
