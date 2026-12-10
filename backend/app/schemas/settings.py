"""Cost and decision-threshold settings schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CostSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cost_ratio: float = Field(gt=0, allow_inf_nan=False)
    threshold: float = Field(ge=0, le=1, allow_inf_nan=False)


class CostSettingsResponse(CostSettingsUpdate):
    version: int
    updated_by_user_id: UUID | None
    updated_at: datetime | None
