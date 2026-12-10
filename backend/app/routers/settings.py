"""Role-protected cost and threshold settings endpoints."""

import csv
import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import User
from backend.app.db.session import get_session
from backend.app.schemas.settings import (
    CostSettingsResponse,
    CostSettingsUpdate,
    CostThresholdAnalysisResponse,
    CostThresholdPoint,
)
from backend.app.security.auth import get_current_user
from backend.app.security.authorization import require_roles
from backend.app.services.audit import record_audit_event
from backend.app.services.settings import current_cost_settings, save_cost_settings

router = APIRouter(prefix="/settings", tags=["settings"])
PROJECT_ROOT = Path(__file__).resolve().parents[3]
THRESHOLD_ANALYSIS_PATH = (
    PROJECT_ROOT / "reports" / "threshold_analysis" / "v1" / "threshold_analysis.json"
)
THRESHOLD_SWEEP_PATH = (
    PROJECT_ROOT / "reports" / "threshold_analysis" / "v1" / "threshold_sweep.csv"
)
_COST_ANALYSIS_ROLES = ("admin", "risk_manager", "analyst")


def _cost_analysis_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Threshold analysis is temporarily unavailable.",
    )


def _read_threshold_metadata() -> dict[str, Any]:
    try:
        metadata = json.loads(THRESHOLD_ANALYSIS_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _cost_analysis_unavailable() from exc
    if not isinstance(metadata, dict):
        raise _cost_analysis_unavailable()
    return metadata


def _finite_number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _cost_analysis_unavailable()
    number = float(value)
    if not math.isfinite(number):
        raise _cost_analysis_unavailable()
    return number


def _csv_integer(row: Mapping[str, str | None], column: str) -> int:
    value = row.get(column)
    if not isinstance(value, str):
        raise _cost_analysis_unavailable()
    try:
        number = int(value)
    except ValueError as exc:
        raise _cost_analysis_unavailable() from exc
    if number < 0:
        raise _cost_analysis_unavailable()
    return number


def _threshold_analysis(
    request: Request,
    variant: Literal["standard", "thin_file"],
) -> CostThresholdAnalysisResponse:
    metadata = _read_threshold_metadata()
    loader = getattr(request.app.state, "model_loader", None)
    model_metadata = getattr(loader, "metadata", None)
    if not isinstance(model_metadata, Mapping):
        raise _cost_analysis_unavailable()
    for key in ("source_sha256", "split_indices_sha256"):
        if (
            not isinstance(model_metadata.get(key), str)
            or metadata.get(key) != model_metadata[key]
        ):
            raise _cost_analysis_unavailable()

    holdout_rows = metadata.get("holdout_rows")
    if (
        isinstance(holdout_rows, bool)
        or not isinstance(holdout_rows, int)
        or holdout_rows <= 0
        or metadata.get("holdout_used_only_for_final_evaluation") is not True
    ):
        raise _cost_analysis_unavailable()
    created_at = metadata.get("created_at_utc")
    cost_assumption = metadata.get("cost_assumption")
    threshold_grid = metadata.get("threshold_grid")
    if (
        not isinstance(created_at, str)
        or not isinstance(cost_assumption, str)
        or not cost_assumption.strip()
        or not isinstance(threshold_grid, list)
    ):
        raise _cost_analysis_unavailable()

    expected_thresholds = [_finite_number(value) for value in threshold_grid]
    if (
        not expected_thresholds
        or len(set(expected_thresholds)) != len(expected_thresholds)
        or any(not 0 <= threshold <= 1 for threshold in expected_thresholds)
    ):
        raise _cost_analysis_unavailable()

    points_by_threshold: dict[float, CostThresholdPoint] = {}
    try:
        with THRESHOLD_SWEEP_PATH.open(encoding="utf-8", newline="") as report_file:
            reader = csv.DictReader(report_file)
            if reader.fieldnames is None:
                raise _cost_analysis_unavailable()
            for row in reader:
                if row.get("variant") != variant or row.get("cost_profile") != "equal_cost":
                    continue
                threshold_text = row.get("threshold")
                if not isinstance(threshold_text, str):
                    raise _cost_analysis_unavailable()
                try:
                    threshold = float(threshold_text)
                except ValueError as exc:
                    raise _cost_analysis_unavailable() from exc
                if (
                    not math.isfinite(threshold)
                    or not 0 <= threshold <= 1
                    or threshold in points_by_threshold
                ):
                    raise _cost_analysis_unavailable()
                try:
                    point = CostThresholdPoint(
                        threshold=threshold,
                        tn=_csv_integer(row, "tn"),
                        fp=_csv_integer(row, "fp"),
                        fn=_csv_integer(row, "fn"),
                        tp=_csv_integer(row, "tp"),
                    )
                except ValidationError as exc:
                    raise _cost_analysis_unavailable() from exc
                if point.tn + point.fp + point.fn + point.tp != holdout_rows:
                    raise _cost_analysis_unavailable()
                points_by_threshold[threshold] = point
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise _cost_analysis_unavailable() from exc

    if set(points_by_threshold) != set(expected_thresholds):
        raise _cost_analysis_unavailable()
    try:
        return CostThresholdAnalysisResponse(
            variant=variant,
            holdout_rows=holdout_rows,
            created_at_utc=created_at,
            cost_assumption=cost_assumption,
            points=[
                points_by_threshold[threshold]
                for threshold in sorted(expected_thresholds)
            ],
        )
    except ValidationError as exc:
        raise _cost_analysis_unavailable() from exc


@router.get(
    "/cost",
    response_model=CostSettingsResponse,
    dependencies=[require_roles("admin", "risk_manager", "analyst")],
)
def get_cost_settings(
    session: Session = Depends(get_session),
) -> CostSettingsResponse:
    return current_cost_settings(session)


@router.get(
    "/cost/analysis",
    response_model=CostThresholdAnalysisResponse,
    dependencies=[require_roles(*_COST_ANALYSIS_ROLES)],
)
def get_cost_threshold_analysis(
    request: Request,
    variant: Literal["standard", "thin_file"] = "standard",
) -> CostThresholdAnalysisResponse:
    return _threshold_analysis(request, variant)


@router.put(
    "/cost",
    response_model=CostSettingsResponse,
    dependencies=[require_roles("risk_manager")],
)
def update_cost_settings(
    values: CostSettingsUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CostSettingsResponse:
    try:
        response = save_cost_settings(session, user, values)
        record_audit_event(
            session,
            request,
            action="settings.cost.updated",
            target=f"cost_threshold:v{response.version}",
            user_id=user.id,
            details={
                "version": response.version,
                "cost_ratio": response.cost_ratio,
                "threshold": response.threshold,
            },
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Settings changed concurrently; reload and retry.",
        ) from exc
    return response
