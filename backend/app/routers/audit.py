"""Admin-only, read-only audit log endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db.models import AuditLog
from backend.app.db.session import get_session
from backend.app.schemas.audit import AuditLogItem, AuditLogPage
from backend.app.security.authorization import require_roles

router = APIRouter(prefix="/admin", tags=["audit"])


@router.get(
    "/audit-logs",
    response_model=AuditLogPage,
    dependencies=[require_roles("admin")],
)
def list_audit_logs(
    session: Session = Depends(get_session),
    user_id: UUID | None = None,
    action: str | None = Query(default=None, min_length=1, max_length=128),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> AuditLogPage:
    filters = []
    if user_id is not None:
        filters.append(AuditLog.user_id == user_id)
    if action is not None:
        filters.append(AuditLog.action == action)

    total = session.scalar(
        select(func.count(AuditLog.id)).where(*filters)
    ) or 0
    records = session.scalars(
        select(AuditLog)
        .where(*filters)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return AuditLogPage(
        items=[AuditLogItem.model_validate(record) for record in records],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size,
    )
