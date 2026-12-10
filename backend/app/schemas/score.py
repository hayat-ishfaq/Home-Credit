"""Request and response schemas for applicant scoring."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_BATCH_SIZE = 100
ScoreVariant = Literal["standard", "thin_file"]


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: ScoreVariant = "standard"
    applicant: dict[str, Any]


class ScoreInputSchemaResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: ScoreVariant
    features: list[str] = Field(min_length=1)
    numeric_features: list[str] = Field(min_length=1)
    categorical_features: list[str] = Field(min_length=1)
    max_batch_size: int = Field(gt=0, le=MAX_BATCH_SIZE)


class ReasonCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: str = Field(min_length=1)
    shap_value: float
    effect: Literal["increases_risk", "decreases_risk"]


class ScoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    variant: Literal["standard", "thin_file"]
    model_version: str = Field(min_length=1)
    default_probability: float = Field(ge=0, le=1)
    decision_threshold: float = Field(default=0.5, ge=0, le=1)
    prediction: Literal[0, 1]
    reasons: list[ReasonCode] = Field(min_length=1, max_length=5)


class ScoreCompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    applicant: dict[str, Any]


class ScoreCompareResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    standard: ScoreResponse
    thin_file: ScoreResponse


class BatchScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: Literal["standard", "thin_file"] = "standard"
    applicants: list[dict[str, Any]] = Field(
        min_length=1,
        max_length=MAX_BATCH_SIZE,
    )


class BatchScoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    results: list[ScoreResponse] = Field(
        min_length=1,
        max_length=MAX_BATCH_SIZE,
    )
