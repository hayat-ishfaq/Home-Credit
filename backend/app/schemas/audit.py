"""Audit log response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogItem(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: UUID
    user_id: UUID | None
    action: str
    target: str
    ip_address: str | None
    details: dict[str, object] | None
    created_at: datetime


class AuditLogPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AuditLogItem]
    page: int
    page_size: int
    total: int
    total_pages: int
