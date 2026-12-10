"""Response schemas for model and fairness information."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ModelVariant = Literal["standard", "thin_file"]
FairnessModelVariant = Literal["with_sensitive_features", "without_sensitive_features"]
SensitiveAttribute = Literal["gender", "age_band"]
FairnessMetric = Literal["approval_rate", "tpr", "fpr"]


class ModelVariantMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    algorithm: str = Field(min_length=1)
    training_rows: int = Field(gt=0)
    roc_auc: float = Field(ge=0, le=1, allow_inf_nan=False)
    pr_auc_average_precision: float = Field(ge=0, le=1, allow_inf_nan=False)
    ks_statistic: float = Field(ge=0, le=1, allow_inf_nan=False)
    brier_score: float = Field(ge=0, le=1, allow_inf_nan=False)


class CalibrationCurvePoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: ModelVariant
    phase: Literal["before", "after"]
    bin_index: int = Field(ge=0)
    count: int = Field(ge=0)
    mean_predicted_probability: float = Field(ge=0, le=1, allow_inf_nan=False)
    observed_default_rate: float = Field(ge=0, le=1, allow_inf_nan=False)


class ModelInformationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str = Field(min_length=1)
    created_at_utc: datetime
    dataset: str = Field(min_length=1)
    calibration_method: str = Field(min_length=1)
    calibration_cv_splits: int = Field(gt=1)
    calibration_fit_rows: int = Field(gt=0)
    holdout_rows: int = Field(gt=0)
    variants: dict[ModelVariant, ModelVariantMetrics]
    calibration_curve: list[CalibrationCurvePoint]


class FairnessGroupMetric(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    model_variant: FairnessModelVariant
    sensitive_attribute: SensitiveAttribute
    group: str = Field(min_length=1)
    threshold: float = Field(ge=0, le=1, allow_inf_nan=False)
    applicant_count: int = Field(ge=0)
    actual_default_count: int = Field(ge=0)
    actual_nondefault_count: int = Field(ge=0)
    approved_count: int = Field(ge=0)
    predicted_default_count: int = Field(ge=0)
    true_positive: int = Field(ge=0)
    false_positive: int = Field(ge=0)
    false_negative: int = Field(ge=0)
    true_negative: int = Field(ge=0)
    approval_rate: float = Field(ge=0, le=1, allow_inf_nan=False)
    tpr: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    fpr: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)


class FairnessGapSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    model_variant: FairnessModelVariant
    sensitive_attribute: SensitiveAttribute
    metric: FairnessMetric
    gap_max_minus_min: float = Field(ge=0, le=1, allow_inf_nan=False)
    minimum_group: str = Field(min_length=1)
    minimum_rate: float = Field(ge=0, le=1, allow_inf_nan=False)
    maximum_group: str = Field(min_length=1)
    maximum_rate: float = Field(ge=0, le=1, allow_inf_nan=False)
    eligible_group_count: int = Field(ge=0)
    excluded_groups: list[str]
    minimum_group_size: int = Field(gt=0)
    gap_without_minus_with: float | None = Field(
        default=None,
        ge=-1,
        le=1,
        allow_inf_nan=False,
    )


class FairnessInformationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audited_at_utc: datetime
    holdout_row_count: int = Field(gt=0)
    threshold: float = Field(ge=0, le=1, allow_inf_nan=False)
    threshold_source: str = Field(min_length=1)
    minimum_group_size_for_gap: int = Field(gt=0)
    group_metrics: list[FairnessGroupMetric]
    gap_summaries: list[FairnessGapSummary]
    interpretation_note: str = Field(min_length=1)
