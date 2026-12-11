"""Password, token, cookie, and login-throttle helpers."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from zxcvbn import zxcvbn

from backend.app.db.models import ApiKey, LoginThrottle, RefreshSession, User
from backend.app.db.session import get_session
from backend.app.security.api_keys import VALID_API_KEY_SCOPES, hash_api_key
from backend.app.services.rate_limit import consume_api_key_limits, consume_ip_limit

ACCESS_TOKEN_MINUTES = 15
REFRESH_TOKEN_DAYS = 30
LOGIN_WINDOW_MINUTES = 15
LOGIN_FAILURE_LIMIT = 5
LOGIN_LOCKOUT_MINUTES = 15
JWT_ISSUER = "creditlens"
JWT_AUDIENCE = "creditlens-api"
REFRESH_COOKIE_NAME = "creditlens_refresh"
REFRESH_COOKIE_PATH = "/auth"

_PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65_536, parallelism=2)
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash("creditlens-invalid-account-dummy")
_BEARER = HTTPBearer(auto_error=False)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_password(password: str, email: str | None = None) -> None:
    if len(password) < 10:
        raise ValueError("Password must contain at least 10 characters.")
    if len(password) > 1024:
        raise ValueError("Password is too long.")
    user_inputs = [email] if email else []
    if zxcvbn(password, user_inputs=user_inputs)["score"] < 3:
        raise ValueError("Choose a less common, harder-to-guess password.")


def hash_password(password: str) -> str:
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def verify_dummy_password(password: str) -> bool:
    return verify_password(password, _DUMMY_PASSWORD_HASH)


def password_needs_rehash(password_hash: str) -> bool:
    return _PASSWORD_HASHER.check_needs_rehash(password_hash)


def _jwt_secret() -> str:
    secret = os.getenv("AUTH_JWT_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("AUTH_JWT_SECRET must be set to at least 32 characters.")
    return secret


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _access_token(user: User, now: datetime) -> str:
    expires_at = now + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    claims = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "must_change_password": user.must_change_password,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": secrets.token_hex(16),
    }
    return jwt.encode(claims, _jwt_secret(), algorithm="HS256")


def create_refresh_token(session: Session, user: User, now: datetime) -> str:
    token = secrets.token_urlsafe(48)
    session.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
            expires_at=now + timedelta(days=REFRESH_TOKEN_DAYS),
        )
    )
    return token


def _secure_cookie_enabled() -> bool:
    value = os.getenv("AUTH_COOKIE_SECURE", "true").strip().lower()
    return value not in {"0", "false", "no", "off"}


def set_refresh_cookie(response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=REFRESH_TOKEN_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=_secure_cookie_enabled(),
        samesite="strict",
        path=os.getenv("REFRESH_COOKIE_PATH", REFRESH_COOKIE_PATH),
    )


def clear_refresh_cookie(response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=_secure_cookie_enabled(),
        samesite="strict",
        path=os.getenv("REFRESH_COOKIE_PATH", REFRESH_COOKIE_PATH),
    )


def _identifier_hash(scope: str, identifier: str) -> str:
    message = f"{scope}:{identifier}".encode("utf-8")
    return hmac.new(_jwt_secret().encode("utf-8"), message, hashlib.sha256).hexdigest()


def _throttle_record(
    session: Session,
    scope: str,
    identifier_hash: str,
) -> LoginThrottle | None:
    return session.scalar(
        select(LoginThrottle)
        .where(
            LoginThrottle.scope == scope,
            LoginThrottle.identifier_hash == identifier_hash,
        )
        .with_for_update()
    )


def _is_locked(session: Session, identifiers: tuple[tuple[str, str], ...], now: datetime) -> bool:
    for scope, identifier in identifiers:
        record = _throttle_record(session, scope, _identifier_hash(scope, identifier))
        if record and record.locked_until:
            if _aware_utc(record.locked_until) > now:
                return True
    return False


def _record_failure(
    session: Session,
    identifiers: tuple[tuple[str, str], ...],
    now: datetime,
) -> None:
    window = timedelta(minutes=LOGIN_WINDOW_MINUTES)
    lockout = timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
    for scope, identifier in identifiers:
        identifier_hash = _identifier_hash(scope, identifier)
        record = _throttle_record(session, scope, identifier_hash)
        if record is None:
            record = LoginThrottle(
                scope=scope,
                identifier_hash=identifier_hash,
                failure_count=0,
                window_started_at=now,
            )
            try:
                with session.begin_nested():
                    session.add(record)
                    session.flush()
            except IntegrityError:
                record = _throttle_record(session, scope, identifier_hash)
                if record is None:
                    raise

        if now - _aware_utc(record.window_started_at) >= window:
            record.failure_count = 0
            record.window_started_at = now
            record.locked_until = None
        record.failure_count += 1
        record.locked_until = (
            now + lockout
            if record.failure_count >= LOGIN_FAILURE_LIMIT
            else None
        )


def _clear_failures(
    session: Session,
    identifiers: tuple[tuple[str, str], ...],
) -> None:
    for scope, identifier in identifiers:
        session.execute(
            delete(LoginThrottle).where(
                LoginThrottle.scope == scope,
                LoginThrottle.identifier_hash == _identifier_hash(scope, identifier),
            )
        )


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER),
    session: Session = Depends(get_session),
) -> User:
    now = _now_utc()
    retry_after = consume_ip_limit(
        session,
        request.client.host if request.client else None,
        now=now,
    )
    session.commit()
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded.",
            headers={"Retry-After": str(retry_after)},
        )

    presented_key = request.headers.get("X-API-Key")
    if presented_key is not None:
        if (
            request.headers.get("Authorization") is not None
            or not presented_key
            or len(presented_key) > 128
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired API key.",
                headers={"WWW-Authenticate": "APIKey"},
            )
        api_key = session.scalar(
            select(ApiKey).where(ApiKey.key_hash == hash_api_key(presented_key))
        )
        if api_key is None or api_key.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired API key.",
                headers={"WWW-Authenticate": "APIKey"},
            )
        user = session.get(User, api_key.user_id)
        if (
            user is None
            or not user.is_active
            or not isinstance(api_key.scopes, list)
            or not api_key.scopes
            or any(
                not isinstance(scope, str) or scope not in VALID_API_KEY_SCOPES
                for scope in api_key.scopes
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired API key.",
                headers={"WWW-Authenticate": "APIKey"},
            )

        endpoint = {
            "/score": "score",
            "/score/compare": "score",
            "/score/batch": "batch",
        }.get(request.url.path)
        key_retry_after = consume_api_key_limits(
            session,
            str(api_key.id),
            endpoint,
            now=now,
        )
        api_key.last_used_at = now
        session.commit()
        if key_retry_after is not None:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded.",
                headers={"Retry-After": str(key_retry_after)},
            )
        request.state.api_key_id = str(api_key.id)
        request.state.api_key_scopes = frozenset(api_key.scopes)
        return user

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = jwt.decode(
            credentials.credentials,
            _jwt_secret(),
            algorithms=["HS256"],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "exp", "iat", "iss", "aud"]},
        )
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def mint_access_token(user: User, now: datetime | None = None) -> tuple[str, int]:
    token = _access_token(user, now or _now_utc())
    return token, ACCESS_TOKEN_MINUTES * 60


def refresh_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def revoke_refresh_token(session: Session, token: str, now: datetime) -> None:
    session.execute(
        update(RefreshSession)
        .where(
            RefreshSession.token_hash == refresh_token_hash(token),
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
