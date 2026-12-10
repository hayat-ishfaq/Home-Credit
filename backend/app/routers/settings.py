"""Role-protected cost and threshold settings endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import User
from backend.app.db.session import get_session
from backend.app.schemas.settings import CostSettingsResponse, CostSettingsUpdate
from backend.app.security.auth import get_current_user
from backend.app.security.authorization import require_roles
from backend.app.services.settings import current_cost_settings, save_cost_settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get(
    "/cost",
    response_model=CostSettingsResponse,
    dependencies=[require_roles("admin", "risk_manager", "analyst")],
)
def get_cost_settings(
    session: Session = Depends(get_session),
) -> CostSettingsResponse:
    return current_cost_settings(session)


@router.put(
    "/cost",
    response_model=CostSettingsResponse,
    dependencies=[require_roles("risk_manager")],
)
def update_cost_settings(
    values: CostSettingsUpdate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CostSettingsResponse:
    try:
        response = save_cost_settings(session, user, values)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Settings changed concurrently; reload and retry.",
        ) from exc
    return response
