"""Admin-only user listing, creation, role changes, and deactivation."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import ApiKey, RefreshSession, User
from backend.app.db.session import get_session
from backend.app.schemas.admin_users import (
    AdminUserCreateRequest,
    AdminUserItem,
    AdminUserPage,
    AdminUserRole,
    AdminUserUpdateRequest,
)
from backend.app.security.auth import (
    get_current_user,
    hash_password,
    normalize_email,
    validate_password,
)
from backend.app.security.authorization import require_roles
from backend.app.services.audit import record_audit_event

router = APIRouter(prefix="/admin/users", tags=["admin users"])


def _email_filters(query: str | None) -> list:
    if query is None or not query.strip():
        return []
    search = query.strip().lower()
    escaped = (
        search.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    return [func.lower(User.email).like(f"%{escaped}%", escape="\\")]


@router.get(
    "",
    response_model=AdminUserPage,
    dependencies=[require_roles("admin")],
)
def list_users(
    response: Response,
    session: Session = Depends(get_session),
    query: str | None = Query(default=None, max_length=320),
    role: AdminUserRole | None = None,
    is_active: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> AdminUserPage:
    filters = _email_filters(query)
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))

    total = session.scalar(select(func.count(User.id)).where(*filters)) or 0
    users = session.scalars(
        select(User)
        .where(*filters)
        .order_by(User.email.asc(), User.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    response.headers["Cache-Control"] = "no-store"
    return AdminUserPage(
        items=[AdminUserItem.model_validate(user) for user in users],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.post(
    "",
    response_model=AdminUserItem,
    status_code=status.HTTP_201_CREATED,
    dependencies=[require_roles("admin")],
)
def create_user(
    payload: AdminUserCreateRequest,
    request: Request,
    response: Response,
    admin: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> AdminUserItem:
    email = normalize_email(payload.email)
    if "@" not in email or any(character.isspace() for character in email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    try:
        validate_password(payload.initial_password, email)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if session.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.initial_password),
        role=payload.role,
        is_active=True,
        must_change_password=True,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if session.scalar(select(User.id).where(User.email == email)) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            ) from exc
        raise

    record_audit_event(
        session,
        request,
        action="user.created",
        target=str(user.id),
        user_id=admin.id,
        details={"role": user.role},
    )
    session.commit()
    session.refresh(user)
    response.headers["Cache-Control"] = "no-store"
    return AdminUserItem.model_validate(user)


@router.patch(
    "/{user_id}",
    response_model=AdminUserItem,
    dependencies=[require_roles("admin")],
)
def update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    request: Request,
    response: Response,
    admin: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> AdminUserItem:
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if user.id == admin.id and (
        (payload.role is not None and payload.role != "admin")
        or payload.is_active is False
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrators cannot demote or deactivate their own account.",
        )

    now = datetime.now(timezone.utc)
    changed = False
    if payload.role is not None and payload.role != user.role:
        previous_role = user.role
        user.role = payload.role
        record_audit_event(
            session,
            request,
            action="user.role_changed",
            target=str(user.id),
            user_id=admin.id,
            details={"previous_role": previous_role, "role": user.role},
        )
        changed = True

    if payload.is_active is not None and payload.is_active != user.is_active:
        user.is_active = payload.is_active
        if payload.is_active:
            action = "user.activated"
        else:
            action = "user.deactivated"
            session.execute(
                update(RefreshSession)
                .where(
                    RefreshSession.user_id == user.id,
                    RefreshSession.revoked_at.is_(None),
                )
                .values(revoked_at=now)
                .execution_options(synchronize_session=False)
            )
            active_keys = session.scalars(
                select(ApiKey).where(
                    ApiKey.user_id == user.id,
                    ApiKey.revoked_at.is_(None),
                )
            ).all()
            for api_key in active_keys:
                api_key.revoked_at = now
                record_audit_event(
                    session,
                    request,
                    action="api_key.revoked",
                    target=str(api_key.id),
                    user_id=admin.id,
                    details={
                        "owner_user_id": str(user.id),
                        "reason": "owner_deactivated",
                    },
                )

        record_audit_event(
            session,
            request,
            action=action,
            target=str(user.id),
            user_id=admin.id,
            details={"role": user.role},
        )
        changed = True

    if changed:
        session.commit()
    response.headers["Cache-Control"] = "no-store"
    return AdminUserItem.model_validate(user)
