"""Authentication endpoint and safeguard tests."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from backend.app.db import Base
from backend.app.db.models import AuditLog, LoginThrottle, RefreshSession, User
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.security.auth import REFRESH_COOKIE_NAME, hash_password
from backend.app.security.bootstrap_admin import create_initial_admin


class AuthenticationEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.environment = patch.dict(
            os.environ,
            {
                "AUTH_JWT_SECRET": "test-auth-secret-with-at-least-32-characters",
                "AUTH_COOKIE_SECURE": "false",
            },
        )
        cls.environment.start()
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.session_factory = sessionmaker(
            bind=cls.engine,
            autoflush=False,
            expire_on_commit=False,
        )
        Base.metadata.create_all(cls.engine)

        def override_session():
            with cls.session_factory() as session:
                yield session

        app.dependency_overrides[get_session] = override_session
        cls.client = TestClient(app)
        cls.client.__enter__()
        cls.password = "Unique-First-Passphrase!2026"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        app.dependency_overrides.pop(get_session, None)
        Base.metadata.drop_all(cls.engine)
        cls.engine.dispose()
        cls.environment.stop()

    def setUp(self) -> None:
        Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)
        with self.session_factory() as session:
            session.add(
                User(
                    email="analyst@example.test",
                    password_hash=hash_password(self.password),
                    role="analyst",
                    is_active=True,
                    must_change_password=True,
                )
            )
            session.commit()

    def post_with_refresh_cookie(self, path: str, token: str):
        self.client.cookies.set("creditlens_refresh", token, path="/auth")
        try:
            return self.client.post(path)
        finally:
            self.client.cookies.delete("creditlens_refresh", path="/auth")

    def test_login_returns_short_lived_access_and_secure_refresh_cookie(self) -> None:
        with patch.dict(os.environ, {"AUTH_COOKIE_SECURE": "true"}):
            response = self.client.post(
                "/auth/login",
                json={"email": " ANALYST@example.test ", "password": self.password},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["token_type"], "Bearer")
        self.assertEqual(payload["expires_in"], 15 * 60)
        self.assertTrue(payload["must_change_password"])
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("secure", cookie)
        self.assertIn("samesite=strict", cookie)
        self.assertIn("path=/auth", cookie)

        identity = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {payload['access_token']}"},
        )
        self.assertEqual(identity.status_code, 200)
        self.assertTrue(identity.json()["must_change_password"])

    def test_successful_and_failed_logins_are_audited_without_email_values(self) -> None:
        failed = self.client.post(
            "/auth/login",
            json={"email": "analyst@example.test", "password": "incorrect"},
        )
        self.assertEqual(failed.status_code, 401)

        succeeded = self.client.post(
            "/auth/login",
            json={"email": "analyst@example.test", "password": self.password},
        )
        self.assertEqual(succeeded.status_code, 200)

        with self.session_factory() as session:
            events = session.scalars(
                select(AuditLog).order_by(AuditLog.created_at, AuditLog.id)
            ).all()
        events_by_action = {event.action: event for event in events}
        self.assertEqual(
            set(events_by_action),
            {"auth.login.failed", "auth.login.succeeded"},
        )
        self.assertTrue(all(event.ip_address for event in events))
        failed_event = events_by_action["auth.login.failed"]
        succeeded_event = events_by_action["auth.login.succeeded"]
        self.assertNotIn("analyst@example.test", failed_event.target)
        self.assertEqual(failed_event.details, {"reason": "invalid_credentials"})
        self.assertEqual(succeeded_event.user_id, failed_event.user_id)

    def test_refresh_rotates_and_logout_revokes_refresh_session(self) -> None:
        login = self.client.post(
            "/auth/login",
            json={"email": "analyst@example.test", "password": self.password},
        )
        original = login.cookies.get("creditlens_refresh")
        self.assertTrue(original)

        refreshed = self.post_with_refresh_cookie("/auth/refresh", original)
        self.assertEqual(refreshed.status_code, 200)
        rotated = refreshed.cookies.get("creditlens_refresh")
        self.assertTrue(rotated)
        self.assertNotEqual(original, rotated)
        self.assertEqual(
            self.post_with_refresh_cookie("/auth/refresh", original).status_code,
            401,
        )

        logout = self.post_with_refresh_cookie("/auth/logout", rotated)
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(
            self.post_with_refresh_cookie("/auth/refresh", rotated).status_code,
            401,
        )
        with self.session_factory() as session:
            active_sessions = session.scalars(
                select(RefreshSession).where(RefreshSession.revoked_at.is_(None))
            ).all()
            self.assertEqual(active_sessions, [])

    def test_password_change_clears_forced_change_and_revokes_refresh_tokens(self) -> None:
        login = self.client.post(
            "/auth/login",
            json={"email": "analyst@example.test", "password": self.password},
        )
        access_token = login.json()["access_token"]
        refresh_token = login.cookies.get("creditlens_refresh")
        changed = self.client.post(
            "/auth/change-password",
            headers={"Authorization": f"Bearer {access_token}"},
            json={
                "current_password": self.password,
                "new_password": "New-Unique-Long-Phrase!2026",
            },
        )
        self.assertEqual(changed.status_code, 204)
        self.assertEqual(
            self.post_with_refresh_cookie("/auth/refresh", refresh_token).status_code,
            401,
        )
        with self.session_factory() as session:
            user = session.scalar(select(User).where(User.email == "analyst@example.test"))
            self.assertIsNotNone(user)
            self.assertFalse(user.must_change_password)
        new_login = self.client.post(
            "/auth/login",
            json={
                "email": "analyst@example.test",
                "password": "New-Unique-Long-Phrase!2026",
            },
        )
        self.assertEqual(new_login.status_code, 200)

    def test_bad_passwords_share_generic_response_then_lock_account(self) -> None:
        unknown = self.client.post(
            "/auth/login",
            json={"email": "unknown@example.test", "password": "incorrect"},
        )
        wrong_password = self.client.post(
            "/auth/login",
            json={"email": "analyst@example.test", "password": "incorrect"},
        )
        self.assertEqual(unknown.status_code, 401)
        self.assertEqual(unknown.json(), wrong_password.json())

        with patch(
            "backend.app.routers.auth._login_identifiers",
            return_value=(("account", "analyst@example.test"),),
        ):
            for _ in range(4):
                response = self.client.post(
                    "/auth/login",
                    json={"email": "analyst@example.test", "password": "incorrect"},
                )
                self.assertEqual(response.status_code, 401)
            locked = self.client.post(
                "/auth/login",
                json={"email": "analyst@example.test", "password": "incorrect"},
            )
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(locked.json()["detail"], "Invalid email or password.")
        with self.session_factory() as session:
            self.assertEqual(
                session.scalar(
                    select(func.max(LoginThrottle.failure_count)).where(
                        LoginThrottle.scope == "account"
                    )
                ),
                5,
            )

    def test_failed_logins_from_one_ip_lock_other_account_attempts(self) -> None:
            for index in range(5):
                response = self.client.post(
                    "/auth/login",
                    json={
                        "email": f"unknown{index}@example.test",
                        "password": "incorrect",
                    },
                )
                self.assertEqual(response.status_code, 401)
            locked = self.client.post(
                "/auth/login",
                json={"email": "another@example.test", "password": "incorrect"},
            )
            self.assertEqual(locked.status_code, 429)
            self.assertEqual(locked.json()["detail"], "Invalid email or password.")

    def test_password_policy_rejects_common_password(self) -> None:
        login = self.client.post(
            "/auth/login",
            json={"email": "analyst@example.test", "password": self.password},
        )
        response = self.client.post(
            "/auth/change-password",
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
            json={
                "current_password": self.password,
                "new_password": "Password123",
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_login_fails_closed_when_signing_secret_is_missing(self) -> None:
        with patch.dict(os.environ, {"AUTH_JWT_SECRET": ""}):
            response = self.client.post(
                "/auth/login",
                json={"email": "analyst@example.test", "password": self.password},
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "Authentication is not configured.")

    def test_seed_admin_is_required_to_change_initial_password(self) -> None:
        with self.session_factory() as session:
            admin = create_initial_admin(
                session,
                "ADMIN@example.test",
                "Initial-Admin-Phrase!2026",
            )
            session.commit()
            self.assertEqual(admin.email, "admin@example.test")
            self.assertEqual(admin.role, "admin")
            self.assertTrue(admin.must_change_password)
            self.assertNotEqual(admin.password_hash, "Initial-Admin-Phrase!2026")

    def test_register_creates_analyst_account_and_rejects_duplicates_or_weak_passwords(self) -> None:
        weak = self.client.post(
            "/auth/register",
            json={"email": "newuser@example.test", "password": "Password123"},
        )
        self.assertEqual(weak.status_code, 422)

        created = self.client.post(
            "/auth/register",
            json={
                "email": "New.User@example.test",
                "password": "Unique-Research-Phrase!2026",
            },
        )
        self.assertEqual(created.status_code, 201)
        body = created.json()
        self.assertIn("access_token", body)
        self.assertFalse(body["must_change_password"])
        self.assertIn(REFRESH_COOKIE_NAME, created.cookies)

        me = self.client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        )
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["email"], "new.user@example.test")
        self.assertEqual(me.json()["role"], "analyst")

        duplicate = self.client.post(
            "/auth/register",
            json={
                "email": "new.user@example.test",
                "password": "Another-Unique-Phrase!2026",
            },
        )
        self.assertEqual(duplicate.status_code, 409)


if __name__ == "__main__":
    unittest.main()
