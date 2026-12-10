"""Owner-managed API keys with Admin oversight."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db.models import ApiKey, User
from backend.app.db.session import get_session
from backend.app.schemas.api_keys import (
    ApiKeyCreateRequest,
    ApiKeyCreated,
    ApiKeyItem,
    ApiKeyPage,
)
from backend.app.security.api_keys import generate_api_key, hash_api_key
from backend.app.security.auth import get_current_user
from backend.app.security.authorization import require_roles
from backend.app.services.audit import record_audit_event

router = APIRouter(tags=["API keys"])
_OWNER_ROLES = ("risk_manager", "analyst")


def _key_page(
    session: Session,
    *,
    filters: list,
    page: int,
    page_size: int,
) -> ApiKeyPage:
    total = session.scalar(select(func.count(ApiKey.id)).where(*filters)) or 0
    keys = session.scalars(
        select(ApiKey)
        .where(*filters)
        .order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ApiKeyPage(
        items=[ApiKeyItem.model_validate(key) for key in keys],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


def _revoke_key(
    session: Session,
    request: Request,
    actor: User,
    api_key: ApiKey,
) -> None:
    if api_key.revoked_at is None:
        api_key.revoked_at = datetime.now(timezone.utc)
        record_audit_event(
            session,
            request,
            action="api_key.revoked",
            target=str(api_key.id),
            user_id=actor.id,
            details={"owner_user_id": str(api_key.user_id)},
        )
        session.commit()


@router.post(
    "/api-keys",
    response_model=ApiKeyCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_roles(*_OWNER_ROLES)],
)
def create_api_key(
    payload: ApiKeyCreateRequest,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> ApiKeyCreated:
    raw_key = generate_api_key()
    api_key = ApiKey(
        user_id=user.id,
        name=payload.name,
        key_hash=hash_api_key(raw_key),
        scopes=payload.scopes,
    )
    session.add(api_key)
    session.flush()
    record_audit_event(
        session,
        request,
        action="api_key.created",
        target=str(api_key.id),
        user_id=user.id,
        details={"name": api_key.name, "scopes": api_key.scopes},
    )
    session.commit()
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return ApiKeyCreated(
        **ApiKeyItem.model_validate(api_key).model_dump(),
        api_key=raw_key,
    )


@router.get(
    "/api-keys",
    response_model=ApiKeyPage,
    dependencies=[require_roles(*_OWNER_ROLES)],
)
def list_owned_api_keys(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ApiKeyPage:
    return _key_page(
        session,
        filters=[ApiKey.user_id == user.id],
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/api-keys/{api_key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[require_roles(*_OWNER_ROLES)],
)
def revoke_owned_api_key(
    api_key_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Response:
    api_key = session.scalar(
        select(ApiKey).where(
            ApiKey.id == api_key_id,
            ApiKey.user_id == user.id,
        )
    )
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found.",
        )
    _revoke_key(session, request, user, api_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/admin/api-keys",
    response_model=ApiKeyPage,
    dependencies=[require_roles("admin")],
)
def list_all_api_keys(
    session: Session = Depends(get_session),
    user_id: UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> ApiKeyPage:
    filters = [ApiKey.user_id == user_id] if user_id is not None else []
    return _key_page(
        session,
        filters=filters,
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/admin/api-keys/{api_key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[require_roles("admin")],
)
def revoke_any_api_key(
    api_key_id: UUID,
    request: Request,
    admin: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Response:
    api_key = session.get(ApiKey, api_key_id)
    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found.",
        )
    _revoke_key(session, request, admin, api_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
