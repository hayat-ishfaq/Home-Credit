"""Create the first administrator from environment-provided credentials."""

from __future__ import annotations

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import User
from backend.app.db.session import SessionLocal
from backend.app.security.auth import hash_password, normalize_email, validate_password


def create_initial_admin(session: Session, email: str, password: str) -> User:
    email = normalize_email(email)
    if "@" not in email or any(character.isspace() for character in email):
        raise ValueError("Set ADMIN_EMAIL to a valid email address.")
    try:
        validate_password(password, email)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    existing_user = session.scalar(select(User).where(User.email == email))
    if existing_user is not None:
        raise ValueError("An account with ADMIN_EMAIL already exists; no changes were made.")
    user = User(
        email=email,
        password_hash=hash_password(password),
        role="admin",
        is_active=True,
        must_change_password=True,
    )
    session.add(user)
    session.flush()
    return user


def main() -> None:
    email = os.getenv("ADMIN_EMAIL", "")
    password = os.getenv("ADMIN_INITIAL_PASSWORD", "")
    jwt_secret = os.getenv("AUTH_JWT_SECRET", "")
    if len(jwt_secret) < 32:
        raise SystemExit("Set AUTH_JWT_SECRET to at least 32 characters before bootstrapping.")
    try:
        with SessionLocal() as session:
            create_initial_admin(session, email, password)
            session.commit()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print("Administrator created. The initial password must be changed after login.")


if __name__ == "__main__":
    main()
