"""Admin user-management request and response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

AdminUserRole = Literal["admin", "risk_manager", "analyst"]


class AdminUserCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    role: AdminUserRole
    initial_password: str = Field(min_length=10, max_length=1024)


class AdminUserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: AdminUserRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_update(self) -> "AdminUserUpdateRequest":
        if self.role is None and self.is_active is None:
            raise ValueError("Provide a role or active-state change.")
        return self


class AdminUserItem(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: UUID
    email: str
    role: AdminUserRole
    is_active: bool
    must_change_password: bool
    created_at: datetime


class AdminUserPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AdminUserItem]
    page: int
    page_size: int
    total: int
    total_pages: int
