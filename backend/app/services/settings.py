"""Versioned application settings shared by API routes."""

from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import Setting, User
from backend.app.schemas.settings import CostSettingsResponse, CostSettingsUpdate

COST_SETTINGS_KEY = "cost_threshold"
DEFAULT_COST_RATIO = 5.0
DEFAULT_THRESHOLD = 0.5


def current_cost_settings(session: Session) -> CostSettingsResponse:
    record = session.scalar(
        select(Setting)
        .where(Setting.key == COST_SETTINGS_KEY)
        .order_by(Setting.version.desc())
        .limit(1)
    )
    if record is None:
        return CostSettingsResponse(
            cost_ratio=DEFAULT_COST_RATIO,
            threshold=DEFAULT_THRESHOLD,
            version=0,
            updated_by_user_id=None,
            updated_at=None,
        )

    try:
        values = CostSettingsUpdate.model_validate(record.value)
    except ValidationError as exc:
        raise RuntimeError("Stored cost settings are invalid.") from exc
    return CostSettingsResponse(
        **values.model_dump(),
        version=record.version,
        updated_by_user_id=record.updated_by_user_id,
        updated_at=record.created_at,
    )


def save_cost_settings(
    session: Session,
    user: User,
    values: CostSettingsUpdate,
) -> CostSettingsResponse:
    latest = session.scalar(
        select(Setting)
        .where(Setting.key == COST_SETTINGS_KEY)
        .order_by(Setting.version.desc())
        .limit(1)
        .with_for_update()
    )
    version = latest.version + 1 if latest is not None else 1
    record = Setting(
        key=COST_SETTINGS_KEY,
        version=version,
        value=values.model_dump(mode="json"),
        updated_by_user_id=user.id,
    )
    session.add(record)
    session.flush()
    return CostSettingsResponse(
        **values.model_dump(),
        version=version,
        updated_by_user_id=user.id,
        updated_at=record.created_at,
    )
