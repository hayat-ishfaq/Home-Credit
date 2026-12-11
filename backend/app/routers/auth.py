"""Authentication endpoints and request-scoped identity."""

from __future__ import annotations

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.db.models import RefreshSession, User
from backend.app.db.session import get_session
from backend.app.schemas.auth import (
    AuthenticatedUserResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from backend.app.security.auth import (
    LOGIN_LOCKOUT_MINUTES,
    REFRESH_COOKIE_NAME,
    _aware_utc,
    _clear_failures,
    _is_locked,
    _jwt_secret,
    _now_utc,
    _record_failure,
    clear_refresh_cookie,
    create_refresh_token,
    get_current_user,
    hash_password,
    mint_access_token,
    normalize_email,
    password_needs_rehash,
    refresh_token_hash,
    revoke_refresh_token,
    set_refresh_cookie,
    validate_password,
    verify_password,
    verify_dummy_password,
)
from backend.app.security.authorization import public_endpoint, require_roles
from backend.app.services.audit import record_audit_event

router = APIRouter(prefix="/auth", tags=["authentication"])
_ALL_ROLES = ("admin", "risk_manager", "analyst")


def _login_identifiers(email: str, request: Request) -> tuple[tuple[str, str], ...]:
    client_ip = request.client.host if request.client else "unknown"
    return (("account", email), ("ip", client_ip))


def _auth_not_configured() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authentication is not configured.",
    )


def _invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[public_endpoint()],
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> TokenResponse:
    """Create an analyst account and issue an initial session."""
    try:
        _jwt_secret()
    except RuntimeError as exc:
        raise _auth_not_configured() from exc

    email = normalize_email(payload.email)
    if (
        "@" not in email
        or any(character.isspace() for character in email)
        or "." not in email.split("@", 1)[1]
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Enter a valid email address.",
        )

    try:
        validate_password(payload.password, email=email)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    existing = session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = _now_utc()
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        role="analyst",
        is_active=True,
        must_change_password=False,
    )
    session.add(user)
    session.flush()
    refresh_token = create_refresh_token(session, user, now)
    access_token, expires_in = mint_access_token(user, now)
    record_audit_event(
        session,
        request,
        action="auth.register.succeeded",
        target=str(user.id),
        user_id=user.id,
        details={"role": user.role},
    )
    session.commit()
    set_refresh_cookie(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        must_change_password=user.must_change_password,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[public_endpoint()],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> TokenResponse:
    email = normalize_email(payload.email)
    if "@" not in email or any(character.isspace() for character in email):
        record_audit_event(
            session,
            request,
            action="auth.login.failed",
            target="authentication",
            details={"reason": "invalid_credentials"},
        )
        session.commit()
        raise _invalid_credentials()
    identifiers = _login_identifiers(email, request)
    now = _now_utc()
    try:
        _jwt_secret()
    except RuntimeError as exc:
        raise _auth_not_configured() from exc

    if _is_locked(session, identifiers, now):
        record_audit_event(
            session,
            request,
            action="auth.login.failed",
            target="authentication",
            details={"reason": "throttled"},
        )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Invalid email or password.",
            headers={"Retry-After": str(LOGIN_LOCKOUT_MINUTES * 60)},
        )

    user = session.scalar(select(User).where(User.email == email))
    valid_password = (
        verify_password(payload.password, user.password_hash)
        if user is not None
        else verify_dummy_password(payload.password)
    )
    if user is None or not user.is_active or not valid_password:
        _record_failure(session, identifiers, now)
        record_audit_event(
            session,
            request,
            action="auth.login.failed",
            target=str(user.id) if user is not None else "unknown_account",
            user_id=user.id if user is not None else None,
            details={"reason": "invalid_credentials"},
        )
        session.commit()
        raise _invalid_credentials()

    _clear_failures(session, identifiers)
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    refresh_token = create_refresh_token(session, user, now)
    try:
        access_token, expires_in = mint_access_token(user, now)
    except RuntimeError as exc:
        session.rollback()
        raise _auth_not_configured() from exc
    record_audit_event(
        session,
        request,
        action="auth.login.succeeded",
        target=str(user.id),
        user_id=user.id,
    )
    session.commit()
    set_refresh_cookie(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        must_change_password=user.must_change_password,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[public_endpoint()],
)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: Session = Depends(get_session),
) -> TokenResponse:
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh session is invalid.")
    try:
        _jwt_secret()
    except RuntimeError as exc:
        raise _auth_not_configured() from exc

    now = _now_utc()
    token_record = session.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == refresh_token_hash(refresh_token))
        .with_for_update()
    )
    if (
        token_record is None
        or token_record.revoked_at is not None
        or _aware_utc(token_record.expires_at) <= now
    ):
        raise HTTPException(status_code=401, detail="Refresh session is invalid.")

    user = session.get(User, token_record.user_id)
    revoke_result = session.execute(
        update(RefreshSession)
        .where(
            RefreshSession.id == token_record.id,
            RefreshSession.revoked_at.is_(None),
            RefreshSession.expires_at > now,
        )
        .values(revoked_at=now)
        .execution_options(synchronize_session=False)
    )
    if revoke_result.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=401, detail="Refresh session is invalid.")
    if user is None or not user.is_active:
        session.commit()
        raise HTTPException(status_code=401, detail="Refresh session is invalid.")

    replacement = create_refresh_token(session, user, now)
    access_token, expires_in = mint_access_token(user, now)
    session.commit()
    set_refresh_cookie(response, replacement)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        must_change_password=user.must_change_password,
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[public_endpoint()],
)
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: Session = Depends(get_session),
) -> Response:
    if refresh_token:
        revoke_refresh_token(session, refresh_token, _now_utc())
        session.commit()
    clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        require_roles(*_ALL_ROLES, allow_password_change_required=True)
    ],
)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Response:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    try:
        validate_password(payload.new_password, user.email)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if verify_password(payload.new_password, user.password_hash):
        raise HTTPException(
            status_code=422,
            detail="New password must be different from the current password.",
        )

    now = _now_utc()
    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    session.execute(
        update(RefreshSession)
        .where(
            RefreshSession.user_id == user.id,
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=now)
        .execution_options(synchronize_session=False)
    )
    session.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get(
    "/me",
    response_model=AuthenticatedUserResponse,
    dependencies=[
        require_roles(*_ALL_ROLES, allow_password_change_required=True)
    ],
)
def get_me(user: User = Depends(get_current_user)) -> AuthenticatedUserResponse:
    return AuthenticatedUserResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        must_change_password=user.must_change_password,
    )
