"""Audit log visibility, filtering, and append-only API tests."""

from __future__ import annotations

import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.db import Base
from backend.app.db.models import AuditLog, User
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.security.auth import mint_access_token


class AuditLogEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.environment = patch.dict(
            os.environ,
            {"AUTH_JWT_SECRET": "audit-test-secret-at-least-32-characters"},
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
        self.user_ids = {}
        with self.session_factory() as session:
            for role in ("admin", "risk_manager", "analyst"):
                user = User(
                    email=f"{role}@audit.test",
                    password_hash="test-only",
                    role=role,
                    is_active=True,
                    must_change_password=False,
                )
                session.add(user)
                session.flush()
                self.user_ids[role] = user.id
            now = datetime.now(timezone.utc)
            session.add_all(
                [
                    AuditLog(
                        user_id=self.user_ids["risk_manager"],
                        action="settings.cost.updated",
                        target="cost_threshold:v1",
                        ip_address="192.0.2.1",
                        details={"version": 1},
                        created_at=now - timedelta(minutes=1),
                    ),
                    AuditLog(
                        user_id=self.user_ids["analyst"],
                        action="batch.scoring.succeeded",
                        target="batch-2",
                        ip_address="192.0.2.2",
                        details={"applicant_count": 2},
                        created_at=now,
                    ),
                ]
            )
            session.commit()

    def authorization(self, role: str) -> dict[str, str]:
        with self.session_factory() as session:
            user = session.get(User, self.user_ids[role])
            token, _ = mint_access_token(user)
        return {"Authorization": f"Bearer {token}"}

    def test_audit_log_is_admin_only(self) -> None:
        allowed = self.client.get(
            "/admin/audit-logs",
            headers=self.authorization("admin"),
        )
        self.assertEqual(allowed.status_code, 200)

        for role in ("risk_manager", "analyst"):
            denied = self.client.get(
                "/admin/audit-logs",
                headers=self.authorization(role),
            )
            self.assertEqual(denied.status_code, 403)

        unauthenticated = self.client.get("/admin/audit-logs")
        self.assertEqual(unauthenticated.status_code, 401)

    def test_audit_log_filters_and_paginates_newest_first(self) -> None:
        response = self.client.get(
            "/admin/audit-logs?page=1&page_size=1",
            headers=self.authorization("admin"),
        )
        self.assertEqual(response.status_code, 200)
        page = response.json()
        self.assertEqual(page["total"], 2)
        self.assertEqual(page["total_pages"], 2)
        self.assertEqual(page["items"][0]["action"], "batch.scoring.succeeded")
        self.assertEqual(page["items"][0]["ip_address"], "192.0.2.2")

        filtered = self.client.get(
            f"/admin/audit-logs?action=settings.cost.updated&user_id={self.user_ids['risk_manager']}",
            headers=self.authorization("admin"),
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.json()["total"], 1)
        self.assertEqual(
            filtered.json()["items"][0]["target"],
            "cost_threshold:v1",
        )

    def test_audit_log_has_no_application_edit_endpoint(self) -> None:
        response = self.client.put(
            "/admin/audit-logs",
            headers=self.authorization("admin"),
            json={"action": "changed"},
        )
        self.assertEqual(response.status_code, 405)
