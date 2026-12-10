"""Deny-by-default route policies for authenticated API access."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from fastapi import Depends, HTTPException, status
from fastapi.params import Depends as DependsParam
from fastapi.routing import APIRoute
from starlette.routing import BaseRoute

from backend.app.db.models import User
from backend.app.security.auth import get_current_user

VALID_ROLES = frozenset({"admin", "risk_manager", "analyst"})
_POLICY_ATTRIBUTE = "__creditlens_required_roles__"
Role = Literal["admin", "risk_manager", "analyst"]


def require_roles(
    *allowed_roles: Role,
    allow_password_change_required: bool = False,
) -> DependsParam:
    if not allowed_roles:
        raise ValueError("At least one role is required; use public_endpoint for public routes.")
    if any(role not in VALID_ROLES for role in allowed_roles):
        raise ValueError("A route policy contains an unknown role.")

    def authorize(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden.",
            )
        if user.must_change_password and not allow_password_change_required:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Password change required.",
            )
        return user

    setattr(authorize, _POLICY_ATTRIBUTE, tuple(allowed_roles))
    return Depends(authorize)


def public_endpoint() -> DependsParam:
    def allow_public() -> None:
        return None

    setattr(allow_public, _POLICY_ATTRIBUTE, ())
    return Depends(allow_public)


def validate_route_permissions(routes: Iterable[BaseRoute]) -> None:
    for route in routes:
        if not isinstance(route, APIRoute):
            continue
        policies = [
            dependency.call
            for dependency in route.dependant.dependencies
            if hasattr(dependency.call, _POLICY_ATTRIBUTE)
        ]
        if len(policies) != 1:
            raise RuntimeError(
                f"API route {route.path!r} must declare exactly one access policy."
            )
