"""API key request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.security.api_keys import ApiKeyScope


class ApiKeyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    scopes: list[ApiKeyScope] = Field(min_length=1, max_length=2)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("API key name must not be blank.")
        return normalized

    @field_validator("scopes")
    @classmethod
    def require_unique_scopes(cls, values: list[ApiKeyScope]) -> list[ApiKeyScope]:
        if len(set(values)) != len(values):
            raise ValueError("API key scopes must be unique.")
        return values


class ApiKeyItem(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: UUID
    user_id: UUID
    name: str
    scopes: list[ApiKeyScope]
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyItem):
    api_key: str


class ApiKeyPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ApiKeyItem]
    page: int
    page_size: int
    total: int
    total_pages: int
