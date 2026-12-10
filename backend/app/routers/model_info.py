"""Role-protected model and aggregate fairness information endpoints."""

import csv
import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any, TypeVar

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ValidationError

from backend.app.schemas.model_info import (
    CalibrationCurvePoint,
    FairnessGapSummary,
    FairnessGroupMetric,
    FairnessInformationResponse,
    ModelInformationResponse,
    ModelVariantMetrics,
)
from backend.app.security.authorization import require_roles

router = APIRouter(tags=["model information", "fairness"])
PROJECT_ROOT = Path(__file__).resolve().parents[3]
MODEL_REPORT_PATH = PROJECT_ROOT / "models" / "v1" / "metadata.json"
CALIBRATION_REPORT_PATH = (
    PROJECT_ROOT / "reports" / "calibration" / "v1" / "calibration_metrics.json"
)
CALIBRATION_CURVE_PATH = (
    PROJECT_ROOT / "reports" / "calibration" / "v1" / "calibration_curves.csv"
)
FAIRNESS_REPORT_PATH = (
    PROJECT_ROOT / "reports" / "fairness" / "v1" / "fairness_audit_metadata.json"
)
FAIRNESS_GROUP_METRICS_PATH = (
    PROJECT_ROOT / "reports" / "fairness" / "v1" / "fairness_group_metrics.csv"
)
FAIRNESS_GAP_SUMMARY_PATH = (
    PROJECT_ROOT / "reports" / "fairness" / "v1" / "fairness_gap_summary.csv"
)
ReportModel = TypeVar("ReportModel", bound=BaseModel)


def _unavailable(report_name: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"{report_name} is temporarily unavailable.",
    )


def _validated_report_model(
    model: type[ReportModel],
    report_name: str,
    **fields: Any,
) -> ReportModel:
    try:
        return model(**fields)
    except ValidationError as exc:
        raise _unavailable(report_name) from exc


def _read_json_object(path: Path, report_name: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _unavailable(report_name) from exc
    if not isinstance(value, dict):
        raise _unavailable(report_name)
    return value


def _read_csv_rows(path: Path, report_name: str) -> list[dict[str, str | None]]:
    try:
        with path.open(encoding="utf-8", newline="") as report_file:
            reader = csv.DictReader(report_file)
            if reader.fieldnames is None:
                raise _unavailable(report_name)
            rows = list(reader)
            if not rows:
                raise _unavailable(report_name)
            return rows
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise _unavailable(report_name) from exc


def _require_mapping(
    value: Mapping[str, Any],
    key: str,
    report_name: str,
) -> Mapping[str, Any]:
    nested = value.get(key)
    if not isinstance(nested, Mapping):
        raise _unavailable(report_name)
    return nested


def _require_text(
    value: Mapping[str, Any],
    key: str,
    report_name: str,
) -> str:
    field = value.get(key)
    if not isinstance(field, str) or not field.strip():
        raise _unavailable(report_name)
    return field


def _require_int(
    value: Mapping[str, Any],
    key: str,
    report_name: str,
) -> int:
    field = value.get(key)
    if isinstance(field, bool) or not isinstance(field, int):
        raise _unavailable(report_name)
    return field


def _require_float(
    value: Mapping[str, Any],
    key: str,
    report_name: str,
) -> float:
    field = value.get(key)
    if isinstance(field, bool) or not isinstance(field, (int, float)):
        raise _unavailable(report_name)
    number = float(field)
    if not math.isfinite(number):
        raise _unavailable(report_name)
    return number


def _csv_text(
    row: Mapping[str, str | None],
    key: str,
    report_name: str,
    *,
    allow_empty: bool = False,
) -> str:
    value = row.get(key)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise _unavailable(report_name)
    return value


def _csv_int(
    row: Mapping[str, str | None],
    key: str,
    report_name: str,
) -> int:
    value = _csv_text(row, key, report_name)
    try:
        return int(value)
    except ValueError as exc:
        raise _unavailable(report_name) from exc


def _csv_float(
    row: Mapping[str, str | None],
    key: str,
    report_name: str,
    *,
    optional: bool = False,
) -> float | None:
    value = _csv_text(row, key, report_name, allow_empty=optional)
    if optional and not value.strip():
        return None
    try:
        number = float(value)
    except ValueError as exc:
        raise _unavailable(report_name) from exc
    if not math.isfinite(number):
        raise _unavailable(report_name)
    return number


def _verify_provenance(
    model_metadata: Mapping[str, Any],
    report: Mapping[str, Any],
    report_name: str,
) -> None:
    for key in ("source_sha256", "split_indices_sha256"):
        if (
            not isinstance(model_metadata.get(key), str)
            or report.get(key) != model_metadata[key]
        ):
            raise _unavailable(report_name)


def _model_metadata(request: Request) -> Mapping[str, Any]:
    loader = getattr(request.app.state, "model_loader", None)
    metadata = getattr(loader, "metadata", None)
    if not isinstance(metadata, Mapping):
        raise _unavailable("Model information")
    return metadata


@router.get(
    "/models",
    response_model=ModelInformationResponse,
    dependencies=[require_roles("admin", "risk_manager", "analyst")],
)
def get_model_information(request: Request) -> ModelInformationResponse:
    model_metadata = _model_metadata(request)
    calibration = _read_json_object(CALIBRATION_REPORT_PATH, "Calibration report")
    _verify_provenance(model_metadata, calibration, "Calibration report")

    model_variants = _require_mapping(model_metadata, "variants", "Model metadata")
    calibration_variants = _require_mapping(
        calibration,
        "variants",
        "Calibration report",
    )
    variants: dict[str, ModelVariantMetrics] = {}
    for variant in ("standard", "thin_file"):
        model_variant = _require_mapping(model_variants, variant, "Model metadata")
        calibration_variant = _require_mapping(
            calibration_variants,
            variant,
            "Calibration report",
        )
        metrics = _require_mapping(
            calibration_variant,
            "calibrated_metrics",
            "Calibration report",
        )
        variants[variant] = _validated_report_model(
            ModelVariantMetrics,
            "Model information",
            algorithm=_require_text(model_variant, "model", "Model metadata"),
            training_rows=_require_int(
                model_variant,
                "train_row_count",
                "Model metadata",
            ),
            roc_auc=_require_float(metrics, "roc_auc", "Calibration report"),
            pr_auc_average_precision=_require_float(
                metrics,
                "pr_auc_average_precision",
                "Calibration report",
            ),
            ks_statistic=_require_float(
                metrics,
                "ks_statistic",
                "Calibration report",
            ),
            brier_score=_require_float(
                metrics,
                "brier_score",
                "Calibration report",
            ),
        )

    calibration_curves = _read_csv_rows(
        CALIBRATION_CURVE_PATH,
        "Calibration curves",
    )
    curve_points = [
        _validated_report_model(
            CalibrationCurvePoint,
            "Calibration curves",
            variant=_csv_text(row, "variant", "Calibration curves"),
            phase=_csv_text(row, "phase", "Calibration curves"),
            bin_index=_csv_int(row, "bin_index", "Calibration curves"),
            count=_csv_int(row, "count", "Calibration curves"),
            mean_predicted_probability=_csv_float(
                row,
                "mean_predicted_probability",
                "Calibration curves",
            ),
            observed_default_rate=_csv_float(
                row,
                "observed_default_rate",
                "Calibration curves",
            ),
        )
        for row in calibration_curves
    ]

    return _validated_report_model(
        ModelInformationResponse,
        "Model information",
        version=_require_text(model_metadata, "version", "Model metadata"),
        created_at_utc=_require_text(
            model_metadata,
            "created_at_utc",
            "Model metadata",
        ),
        dataset=_require_text(model_metadata, "source_file", "Model metadata"),
        calibration_method=_require_text(
            calibration,
            "calibration_method",
            "Calibration report",
        ),
        calibration_cv_splits=_require_int(
            calibration,
            "calibration_cv_splits",
            "Calibration report",
        ),
        calibration_fit_rows=_require_int(
            calibration,
            "calibration_fit_rows",
            "Calibration report",
        ),
        holdout_rows=_require_int(
            calibration,
            "holdout_rows",
            "Calibration report",
        ),
        variants=variants,
        calibration_curve=curve_points,
    )


@router.get(
    "/fairness",
    response_model=FairnessInformationResponse,
    dependencies=[require_roles("admin", "risk_manager")],
)
def get_fairness_information() -> FairnessInformationResponse:
    report = _read_json_object(FAIRNESS_REPORT_PATH, "Fairness report")
    model_metadata = _read_json_object(MODEL_REPORT_PATH, "Model metadata")
    _verify_provenance(model_metadata, report, "Fairness report")

    group_rows = _read_csv_rows(
        FAIRNESS_GROUP_METRICS_PATH,
        "Fairness group metrics",
    )
    group_metrics = [
        _validated_report_model(
            FairnessGroupMetric,
            "Fairness group metrics",
            model_variant=_csv_text(row, "model_variant", "Fairness group metrics"),
            sensitive_attribute=_csv_text(
                row,
                "sensitive_attribute",
                "Fairness group metrics",
            ),
            group=_csv_text(row, "group", "Fairness group metrics"),
            threshold=_csv_float(row, "threshold", "Fairness group metrics"),
            applicant_count=_csv_int(row, "applicant_count", "Fairness group metrics"),
            actual_default_count=_csv_int(
                row,
                "actual_default_count",
                "Fairness group metrics",
            ),
            actual_nondefault_count=_csv_int(
                row,
                "actual_nondefault_count",
                "Fairness group metrics",
            ),
            approved_count=_csv_int(row, "approved_count", "Fairness group metrics"),
            predicted_default_count=_csv_int(
                row,
                "predicted_default_count",
                "Fairness group metrics",
            ),
            true_positive=_csv_int(row, "true_positive", "Fairness group metrics"),
            false_positive=_csv_int(row, "false_positive", "Fairness group metrics"),
            false_negative=_csv_int(row, "false_negative", "Fairness group metrics"),
            true_negative=_csv_int(row, "true_negative", "Fairness group metrics"),
            approval_rate=_csv_float(row, "approval_rate", "Fairness group metrics"),
            tpr=_csv_float(row, "tpr", "Fairness group metrics", optional=True),
            fpr=_csv_float(row, "fpr", "Fairness group metrics", optional=True),
        )
        for row in group_rows
    ]

    gap_rows = _read_csv_rows(
        FAIRNESS_GAP_SUMMARY_PATH,
        "Fairness gap summaries",
    )
    gap_summaries: list[FairnessGapSummary] = []
    for row in gap_rows:
        excluded_groups_text = _csv_text(
            row,
            "excluded_groups",
            "Fairness gap summaries",
            allow_empty=True,
        )
        try:
            excluded_groups = json.loads(excluded_groups_text)
        except json.JSONDecodeError as exc:
            raise _unavailable("Fairness gap summaries") from exc
        if not isinstance(excluded_groups, list) or not all(
            isinstance(group, str) for group in excluded_groups
        ):
            raise _unavailable("Fairness gap summaries")
        gap_summaries.append(
            _validated_report_model(
                FairnessGapSummary,
                "Fairness gap summaries",
                model_variant=_csv_text(row, "model_variant", "Fairness gap summaries"),
                sensitive_attribute=_csv_text(
                    row,
                    "sensitive_attribute",
                    "Fairness gap summaries",
                ),
                metric=_csv_text(row, "metric", "Fairness gap summaries"),
                gap_max_minus_min=_csv_float(
                    row,
                    "gap_max_minus_min",
                    "Fairness gap summaries",
                ),
                minimum_group=_csv_text(row, "minimum_group", "Fairness gap summaries"),
                minimum_rate=_csv_float(
                    row,
                    "minimum_rate",
                    "Fairness gap summaries",
                ),
                maximum_group=_csv_text(row, "maximum_group", "Fairness gap summaries"),
                maximum_rate=_csv_float(
                    row,
                    "maximum_rate",
                    "Fairness gap summaries",
                ),
                eligible_group_count=_csv_int(
                    row,
                    "eligible_group_count",
                    "Fairness gap summaries",
                ),
                excluded_groups=excluded_groups,
                minimum_group_size=_csv_int(
                    row,
                    "minimum_group_size",
                    "Fairness gap summaries",
                ),
                gap_without_minus_with=_csv_float(
                    row,
                    "gap_without_minus_with",
                    "Fairness gap summaries",
                    optional=True,
                ),
            )
        )

    return _validated_report_model(
        FairnessInformationResponse,
        "Fairness report",
        audited_at_utc=_require_text(report, "created_at_utc", "Fairness report"),
        holdout_row_count=_require_int(report, "holdout_row_count", "Fairness report"),
        threshold=_require_float(report, "threshold", "Fairness report"),
        threshold_source=_require_text(
            report,
            "threshold_source",
            "Fairness report",
        ),
        minimum_group_size_for_gap=_require_int(
            report,
            "minimum_group_size_for_gap",
            "Fairness report",
        ),
        group_metrics=group_metrics,
        gap_summaries=gap_summaries,
        interpretation_note=_require_text(
            report,
            "interpretation_note",
            "Fairness report",
        ),
    )
