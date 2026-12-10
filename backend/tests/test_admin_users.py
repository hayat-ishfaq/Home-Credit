"""Admin user lifecycle and audit-event coverage."""

from __future__ import annotations

import hashlib
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.db import Base
from backend.app.db.models import ApiKey, AuditLog, RefreshSession, User
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.security.auth import mint_access_token, verify_password


class AdminUserEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.environment = patch.dict(
            os.environ,
            {
                "AUTH_JWT_SECRET": "admin-user-test-secret-at-least-32-characters",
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

        def override_session():
            with cls.session_factory() as session:
                yield session

        app.dependency_overrides[get_session] = override_session
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        app.dependency_overrides.pop(get_session, None)
        cls.engine.dispose()
        cls.environment.stop()

    def setUp(self) -> None:
        Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)
        self.user_ids: dict[str, UUID] = {}
        with self.session_factory() as session:
            for role in ("admin", "analyst"):
                user = User(
                    email=f"{role}@admin-user.test",
                    password_hash="test-only",
                    role=role,
                    is_active=True,
                    must_change_password=False,
                )
                session.add(user)
                session.flush()
                self.user_ids[role] = user.id
            session.commit()

    def authorization(self, role: str) -> dict[str, str]:
        with self.session_factory() as session:
            user = session.get(User, self.user_ids[role])
            token, _ = mint_access_token(user)
        return {"Authorization": f"Bearer {token}"}

    def test_create_requires_password_change_and_audits_without_credentials(self) -> None:
        password = "Tide7!Juniper-Quartz-91"
        response = self.client.post(
            "/admin/users",
            json={
                "email": "  New.User@Example.test ",
                "role": "analyst",
                "initial_password": password,
            },
            headers=self.authorization("admin"),
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["cache-control"], "no-store")
        created = response.json()
        self.assertEqual(created["email"], "new.user@example.test")
        self.assertEqual(created["role"], "analyst")
        self.assertTrue(created["is_active"])
        self.assertTrue(created["must_change_password"])
        self.assertNotIn("password_hash", created)
        self.assertNotIn("initial_password", created)

        login = self.client.post(
            "/auth/login",
            json={"email": created["email"], "password": password},
        )
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.json()["must_change_password"])

        with self.session_factory() as session:
            user = session.get(User, UUID(created["id"]))
            self.assertTrue(verify_password(password, user.password_hash))
            audit = session.scalar(
                select(AuditLog).where(AuditLog.action == "user.created")
            )
            self.assertEqual(audit.user_id, self.user_ids["admin"])
            self.assertEqual(audit.target, created["id"])
            self.assertEqual(audit.ip_address, "testclient")
            self.assertEqual(audit.details, {"role": "analyst"})
            self.assertNotIn(password, str(audit.details))

    def test_role_change_and_deactivation_revoke_credentials_and_audit(self) -> None:
        analyst_auth = self.authorization("analyst")
        created_key = self.client.post(
            "/api-keys",
            json={"name": "analyst-key", "scopes": ["score"]},
            headers=analyst_auth,
        )
        self.assertEqual(created_key.status_code, 201)
        key_value = created_key.json()["api_key"]

        with self.session_factory() as session:
            refresh = RefreshSession(
                user_id=self.user_ids["analyst"],
                token_hash=hashlib.sha256(b"test-refresh-token").hexdigest(),
                expires_at=datetime.now(timezone.utc) + timedelta(days=1),
            )
            session.add(refresh)
            session.commit()
            refresh_id = refresh.id

        response = self.client.patch(
            f"/admin/users/{self.user_ids['analyst']}",
            json={"role": "risk_manager", "is_active": False},
            headers=self.authorization("admin"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["role"], "risk_manager")
        self.assertFalse(response.json()["is_active"])

        self.assertEqual(
            self.client.get(
                "/score/schema?variant=standard",
                headers={"X-API-Key": key_value},
            ).status_code,
            401,
        )
        with self.session_factory() as session:
            api_key = session.scalar(select(ApiKey).where(ApiKey.user_id == self.user_ids["analyst"]))
            refresh = session.get(RefreshSession, refresh_id)
            actions = session.scalars(
                select(AuditLog.action).where(
                    AuditLog.target.in_(
                        [str(self.user_ids["analyst"]), str(api_key.id)]
                    )
                )
            ).all()
            self.assertIsNotNone(api_key.revoked_at)
            self.assertIsNotNone(refresh.revoked_at)
            self.assertIn("user.role_changed", actions)
            self.assertIn("user.deactivated", actions)
            self.assertIn("api_key.revoked", actions)

        reactivated = self.client.patch(
            f"/admin/users/{self.user_ids['analyst']}",
            json={"is_active": True},
            headers=self.authorization("admin"),
        )
        self.assertEqual(reactivated.status_code, 200)
        self.assertTrue(reactivated.json()["is_active"])
        with self.session_factory() as session:
            api_key = session.scalar(select(ApiKey).where(ApiKey.user_id == self.user_ids["analyst"]))
            self.assertIsNotNone(api_key.revoked_at)
            self.assertIsNotNone(
                session.scalar(
                    select(AuditLog).where(
                        AuditLog.action == "user.activated",
                        AuditLog.target == str(self.user_ids["analyst"]),
                    )
                )
            )

    def test_admin_permissions_self_protection_and_duplicate_email(self) -> None:
        self.assertEqual(
            self.client.get("/admin/users").status_code,
            401,
        )
        self.assertEqual(
            self.client.get(
                "/admin/users",
                headers=self.authorization("analyst"),
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(
                f"/admin/users/{self.user_ids['admin']}",
                json={"is_active": False},
                headers=self.authorization("admin"),
            ).status_code,
            409,
        )

        duplicate = self.client.post(
            "/admin/users",
            json={
                "email": " ADMIN@ADMIN-USER.TEST ",
                "role": "analyst",
                "initial_password": "Tide7!Juniper-Quartz-91",
            },
            headers=self.authorization("admin"),
        )
        self.assertEqual(duplicate.status_code, 409)

        no_change = self.client.patch(
            f"/admin/users/{self.user_ids['analyst']}",
            json={},
            headers=self.authorization("admin"),
        )
        self.assertEqual(no_change.status_code, 422)

    def test_admin_browser_mutations_are_allowed_by_cors(self) -> None:
        for path, method in (
            (f"/admin/users/{self.user_ids['analyst']}", "PATCH"),
            (f"/admin/api-keys/{self.user_ids['analyst']}", "DELETE"),
        ):
            with self.subTest(method=method):
                response = self.client.options(
                    path,
                    headers={
                        "Origin": "http://localhost:3000",
                        "Access-Control-Request-Method": method,
                        "Access-Control-Request-Headers": "authorization,content-type",
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    method,
                    response.headers["access-control-allow-methods"],
                )
