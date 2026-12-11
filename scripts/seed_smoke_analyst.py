"""Seed a synthetic analyst only in an explicitly disposable smoke-test database."""
import os

from backend.app.db.models import User
from backend.app.db.session import SessionLocal
from backend.app.security.auth import hash_password

if os.environ.get("DISPOSABLE_SMOKE_TEST") != "1":
    raise SystemExit("Requires a disposable test database")
with SessionLocal.begin() as session:
    session.add(User(email="analyst@example.test", role="analyst", is_active=True,
                     must_change_password=False, password_hash=hash_password(os.environ["DEMO_PASSWORD"])))
