"""Owner-scoped prediction and batch history endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, cast, func, select
from sqlalchemy.orm import Session

from backend.app.db.models import BatchJob, ModelVersion, Prediction, User
from backend.app.db.session import get_session
from backend.app.schemas.history import (
    BatchHistoryDetail,
    PredictionHistoryDetail,
    PredictionHistoryItem,
    PredictionHistoryPage,
)
from backend.app.security.auth import get_current_user
from backend.app.security.authorization import require_roles

router = APIRouter(tags=["history"])
_HISTORY_ROLES = ("risk_manager", "analyst")


def _id_search(column, query: str | None):
    if query is None:
        return None
    normalized = query.strip().replace("-", "").lower()
    if not normalized:
        return None
    escaped = (
        normalized.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return func.lower(func.replace(cast(column, String), "-", "")).ilike(
        f"%{escaped}%",
        escape="\\",
    )


def _date_filters(
    column,
    created_from: datetime | None,
    created_to: datetime | None,
) -> list:
    normalized_from = _as_utc(created_from) if created_from is not None else None
    normalized_to = _as_utc(created_to) if created_to is not None else None
    if (
        normalized_from is not None
        and normalized_to is not None
        and normalized_from > normalized_to
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="'created_from' must not be later than 'created_to'.",
        )
    filters = []
    if normalized_from is not None:
        filters.append(column >= normalized_from)
    if normalized_to is not None:
        filters.append(column <= normalized_to)
    return filters


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _prediction_filters(
    user: User,
    *,
    query: str | None,
    variant: Literal["standard", "thin_file"] | None,
    prediction: int | None,
    source: Literal["single", "compare", "batch"] | None,
    created_from: datetime | None,
    created_to: datetime | None,
) -> list:
    filters = []
    if user.role == "analyst":
        filters.append(Prediction.scored_by_user_id == user.id)
    search = _id_search(Prediction.id, query)
    if search is not None:
        filters.append(search)
    if variant is not None:
        filters.append(Prediction.variant == variant)
    if prediction is not None:
        filters.append(Prediction.prediction == prediction)
    if source is not None:
        filters.append(Prediction.source == source)
    filters.extend(_date_filters(Prediction.created_at, created_from, created_to))
    return filters


def _history_item(
    prediction: Prediction,
    model_version: str,
) -> PredictionHistoryItem:
    return PredictionHistoryItem(
        id=prediction.id,
        source=prediction.source,
        variant=prediction.variant,
        default_probability=prediction.default_probability,
        decision_threshold=prediction.decision_threshold,
        prediction=prediction.prediction,
        version=model_version,
        created_at=prediction.created_at,
    )


def _history_detail(
    prediction: Prediction,
    model_version: str,
) -> PredictionHistoryDetail:
    item = _history_item(prediction, model_version)
    return PredictionHistoryDetail(
        **item.model_dump(),
        reasons=prediction.reason_codes,
    )


@router.get(
    "/predictions",
    response_model=PredictionHistoryPage,
    dependencies=[require_roles(*_HISTORY_ROLES)],
)
def list_predictions(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    query: str | None = Query(default=None, max_length=64),
    variant: Literal["standard", "thin_file"] | None = None,
    prediction: int | None = Query(default=None, ge=0, le=1),
    source: Literal["single", "compare", "batch"] | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PredictionHistoryPage:
    filters = _prediction_filters(
        user,
        query=query,
        variant=variant,
        prediction=prediction,
        source=source,
        created_from=created_from,
        created_to=created_to,
    )
    total = session.scalar(
        select(func.count(Prediction.id)).where(*filters)
    ) or 0
    records = session.execute(
        select(Prediction, ModelVersion.version_label)
        .join(ModelVersion, Prediction.model_version_id == ModelVersion.id)
        .where(*filters)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PredictionHistoryPage(
        items=[_history_item(prediction, version) for prediction, version in records],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.get(
    "/predictions/{prediction_id}",
    response_model=PredictionHistoryDetail,
    dependencies=[require_roles(*_HISTORY_ROLES)],
)
def get_prediction(
    prediction_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> PredictionHistoryDetail:
    filters = [Prediction.id == prediction_id]
    if user.role == "analyst":
        filters.append(Prediction.scored_by_user_id == user.id)
    record = session.execute(
        select(Prediction, ModelVersion.version_label)
        .join(ModelVersion, Prediction.model_version_id == ModelVersion.id)
        .where(*filters)
    ).one_or_none()
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="History record not found.",
        )
    prediction, version = record
    return _history_detail(prediction, version)


@router.get(
    "/batch/{batch_id}",
    response_model=BatchHistoryDetail,
    dependencies=[require_roles(*_HISTORY_ROLES)],
)
def get_batch_history(
    batch_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> BatchHistoryDetail:
    filters = [BatchJob.id == batch_id]
    if user.role == "analyst":
        filters.append(BatchJob.user_id == user.id)
    batch = session.scalar(select(BatchJob).where(*filters))
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="History record not found.",
        )

    prediction_filters = [Prediction.batch_job_id == batch.id]
    if user.role == "analyst":
        prediction_filters.append(Prediction.scored_by_user_id == user.id)
    records = session.execute(
        select(Prediction, ModelVersion.version_label)
        .join(ModelVersion, Prediction.model_version_id == ModelVersion.id)
        .where(*prediction_filters)
        .order_by(Prediction.created_at.asc(), Prediction.id.asc())
    ).all()
    return BatchHistoryDetail(
        id=batch.id,
        status=batch.status,
        total_count=batch.total_count,
        success_count=batch.success_count,
        failure_count=batch.failure_count,
        created_at=batch.created_at,
        completed_at=batch.completed_at,
        predictions=[
            _history_detail(prediction, version)
            for prediction, version in records
        ],
    )
