"""API key ownership, scoping, revocation, and rate-limit tests."""

from __future__ import annotations

import base64
import hashlib
import os
import unittest
from unittest.mock import patch
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.db import Base
from backend.app.db.models import ApiKey, AuditLog, RateLimitCounter, User
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.security.auth import mint_access_token
from backend.app.services import rate_limit


class ApiKeyEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.environment = patch.dict(
            os.environ,
            {"AUTH_JWT_SECRET": "api-key-test-secret-at-least-32-characters"},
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
                    email=f"{role}@api-key.test",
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

    def create_key(
        self,
        role: str = "analyst",
        *,
        name: str = "integration",
        scopes: list[str] | None = None,
    ) -> dict:
        return self.client.post(
            "/api-keys",
            json={"name": name, "scopes": scopes or ["score", "batch"]},
            headers=self.authorization(role),
        ).json()

    def test_creation_shows_key_once_and_stores_only_its_hash(self) -> None:
        response = self.client.post(
            "/api-keys",
            json={"name": "  scheduled scoring  ", "scopes": ["batch"]},
            headers=self.authorization("analyst"),
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["pragma"], "no-cache")
        created = response.json()
        api_key = created["api_key"]
        encoded_entropy = api_key.removeprefix("cl_")
        decoded_entropy = base64.urlsafe_b64decode(
            encoded_entropy + "=" * (-len(encoded_entropy) % 4)
        )
        self.assertEqual(len(decoded_entropy), 32)
        self.assertEqual(created["name"], "scheduled scoring")
        self.assertEqual(created["scopes"], ["batch"])

        with self.session_factory() as session:
            stored = session.get(ApiKey, UUID(created["id"]))
            self.assertEqual(
                stored.key_hash,
                hashlib.sha256(api_key.encode("utf-8")).hexdigest(),
            )
            self.assertNotEqual(stored.key_hash, api_key)
            self.assertEqual(stored.user_id, self.user_ids["analyst"])
            audit = session.scalar(select(AuditLog))
            self.assertEqual(audit.action, "api_key.created")
            self.assertEqual(audit.target, created["id"])
            self.assertNotIn(api_key, str(audit.details))

        owner_list = self.client.get(
            "/api-keys",
            headers=self.authorization("analyst"),
        )
        self.assertEqual(owner_list.status_code, 200)
        item = owner_list.json()["items"][0]
        self.assertNotIn("api_key", item)
        self.assertNotIn("key_hash", item)
        self.assertNotIn(api_key, owner_list.text)
        used = self.client.get(
            "/score/schema?variant=standard",
            headers={"X-API-Key": api_key},
        )
        self.assertEqual(used.status_code, 200)
        with self.session_factory() as session:
            stored = session.get(ApiKey, UUID(created["id"]))
            self.assertIsNotNone(stored.last_used_at)

    def test_scopes_are_enforced_and_api_keys_cannot_manage_keys(self) -> None:
        batch_key = self.create_key(scopes=["batch"])["api_key"]
        schema = self.client.get(
            "/score/schema?variant=standard",
            headers={"X-API-Key": batch_key},
        )
        self.assertEqual(schema.status_code, 200)

        wrong_scope = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": {}},
            headers={"X-API-Key": batch_key},
        )
        self.assertEqual(wrong_scope.status_code, 403)

        score_key = self.create_key(scopes=["score"])["api_key"]
        allowed_score_scope = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": {}},
            headers={"X-API-Key": score_key},
        )
        self.assertEqual(allowed_score_scope.status_code, 422)
        wrong_score_schema_scope = self.client.get(
            "/score/schema?variant=standard",
            headers={"X-API-Key": score_key},
        )
        self.assertEqual(wrong_score_schema_scope.status_code, 403)

        management_attempt = self.client.get(
            "/api-keys",
            headers={"X-API-Key": batch_key},
        )
        self.assertEqual(management_attempt.status_code, 403)
        url_key = self.client.get(
            f"/score/schema?variant=standard&api_key={batch_key}",
        )
        self.assertEqual(url_key.status_code, 401)

        invalid_key = self.client.post(
            "/api-keys",
            json={"name": "bad", "scopes": ["admin"]},
            headers=self.authorization("analyst"),
        )
        duplicate_scopes = self.client.post(
            "/api-keys",
            json={"name": "bad", "scopes": ["score", "score"]},
            headers=self.authorization("analyst"),
        )
        self.assertEqual(invalid_key.status_code, 422)
        self.assertEqual(duplicate_scopes.status_code, 422)

    def test_api_key_header_is_allowed_for_configured_cors_origin(self) -> None:
        response = self.client.options(
            "/score",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "x-api-key,content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "x-api-key",
            response.headers["access-control-allow-headers"].lower(),
        )

    def test_owner_revocation_and_admin_oversight(self) -> None:
        created = self.create_key(role="risk_manager", scopes=["score"])
        key_id = created["id"]
        key_uuid = UUID(key_id)
        raw_key = created["api_key"]

        unrelated_owner = self.client.get(
            "/api-keys",
            headers=self.authorization("analyst"),
        )
        self.assertEqual(unrelated_owner.status_code, 200)
        self.assertEqual(unrelated_owner.json()["total"], 0)

        admin_list = self.client.get(
            "/admin/api-keys",
            headers=self.authorization("admin"),
        )
        self.assertEqual(admin_list.status_code, 200)
        self.assertEqual(admin_list.json()["total"], 1)
        self.assertNotIn("key_hash", admin_list.text)
        self.assertNotIn(raw_key, admin_list.text)
        denied_admin_list = self.client.get(
            "/admin/api-keys",
            headers=self.authorization("risk_manager"),
        )
        self.assertEqual(denied_admin_list.status_code, 403)

        denied_admin_create = self.client.post(
            "/api-keys",
            json={"name": "admin key", "scopes": ["score"]},
            headers=self.authorization("admin"),
        )
        self.assertEqual(denied_admin_create.status_code, 403)

        other_owner_revoke = self.client.delete(
            f"/api-keys/{key_id}",
            headers=self.authorization("analyst"),
        )
        self.assertEqual(other_owner_revoke.status_code, 404)

        admin_revoke = self.client.delete(
            f"/admin/api-keys/{key_id}",
            headers=self.authorization("admin"),
        )
        self.assertEqual(admin_revoke.status_code, 204)
        invalid_after_revoke = self.client.get(
            "/score/schema?variant=standard",
            headers={"X-API-Key": raw_key},
        )
        self.assertEqual(invalid_after_revoke.status_code, 401)

        with self.session_factory() as session:
            stored = session.get(ApiKey, key_uuid)
            self.assertIsNotNone(stored.revoked_at)
            events = session.scalars(
                select(AuditLog).where(AuditLog.action == "api_key.revoked")
            ).all()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0].user_id, self.user_ids["admin"])

        owner_key = self.create_key(role="analyst", scopes=["score"])
        owner_revoke = self.client.delete(
            f"/api-keys/{owner_key['id']}",
            headers=self.authorization("analyst"),
        )
        self.assertEqual(owner_revoke.status_code, 204)

    def test_api_key_global_limit_returns_retry_after(self) -> None:
        api_key = self.create_key(scopes=["batch"])["api_key"]
        headers = {"X-API-Key": api_key}
        with patch.object(rate_limit, "API_KEY_REQUESTS_PER_MINUTE", 1):
            first = self.client.get(
                "/score/schema?variant=standard",
                headers=headers,
            )
            limited = self.client.get(
                "/score/schema?variant=standard",
                headers=headers,
            )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)

    def test_api_key_endpoint_limit_returns_retry_after(self) -> None:
        api_key = self.create_key(scopes=["batch"])["api_key"]
        headers = {"X-API-Key": api_key}
        payload = {"variant": "thin_file", "applicants": [{}]}
        with patch.object(rate_limit, "API_KEY_BATCH_REQUESTS_PER_MINUTE", 1):
            first = self.client.post("/score/batch", json=payload, headers=headers)
            limited = self.client.post("/score/batch", json=payload, headers=headers)
        self.assertEqual(first.status_code, 422)
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)

    def test_api_key_score_limit_returns_retry_after(self) -> None:
        api_key = self.create_key(scopes=["score"])["api_key"]
        headers = {"X-API-Key": api_key}
        payload = {"variant": "standard", "applicant": {}}
        with patch.object(rate_limit, "API_KEY_SCORE_REQUESTS_PER_MINUTE", 1):
            first = self.client.post("/score", json=payload, headers=headers)
            limited = self.client.post("/score", json=payload, headers=headers)
        self.assertEqual(first.status_code, 422)
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)

    def test_ip_limit_is_shared_across_different_keys(self) -> None:
        first_key = self.create_key(scopes=["batch"])["api_key"]
        second_key = self.create_key(scopes=["batch"])["api_key"]
        with self.session_factory() as session:
            session.execute(delete(RateLimitCounter))
            session.commit()
        with patch.object(rate_limit, "GLOBAL_IP_REQUESTS_PER_MINUTE", 1):
            first = self.client.get(
                "/score/schema?variant=standard",
                headers={"X-API-Key": first_key},
            )
            limited = self.client.get(
                "/score/schema?variant=standard",
                headers={"X-API-Key": second_key},
            )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)
        with self.session_factory() as session:
            counters = session.scalars(select(RateLimitCounter)).all()
            self.assertSetEqual(
                {counter.scope for counter in counters},
                {"ip", "api_key"},
            )


if __name__ == "__main__":
    unittest.main()
