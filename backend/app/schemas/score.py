"""Request and response schemas for applicant scoring."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: Literal["standard", "thin_file"] = "standard"
    applicant: dict[str, Any]


class ScoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: Literal["standard", "thin_file"]
    default_probability: float = Field(ge=0, le=1)
    decision_threshold: float = Field(default=0.5, ge=0, le=1)
    prediction: Literal[0, 1]
    reasons: list[dict[str, float | str]] = Field(default_factory=list)


class ScoreCompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    applicant: dict[str, Any]


class ScoreCompareResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    standard: ScoreResponse
    thin_file: ScoreResponse
