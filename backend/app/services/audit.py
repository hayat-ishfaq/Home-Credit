"""Helpers for appending immutable audit events within request transactions."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from backend.app.db.models import AuditLog


def record_audit_event(
    session: Session,
    request: Request,
    *,
    action: str,
    target: str,
    user_id: UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    client_ip = request.client.host if request.client else None
    session.add(
        AuditLog(
            user_id=user_id,
            action=action,
            target=target,
            ip_address=client_ip,
            details=details,
        )
    )
