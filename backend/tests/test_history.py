"""Prediction and batch history authorization tests."""

from __future__ import annotations

import os
import unittest
from datetime import datetime
from hashlib import sha256
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.db import Base
from backend.app.db.models import (
    Application,
    BatchJob,
    ModelVersion,
    Prediction,
    User,
)
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.security.auth import mint_access_token


class PredictionHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.environment = patch.dict(
            os.environ,
            {"AUTH_JWT_SECRET": "history-test-secret-at-least-32-characters"},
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
        self.prediction_ids = {}
        with self.session_factory() as session:
            for role, email in (
                ("admin", "admin@example.test"),
                ("risk_manager", "risk@example.test"),
                ("analyst", "analyst@example.test"),
                ("analyst", "other-analyst@example.test"),
            ):
                user = User(
                    email=email,
                    password_hash="test-only",
                    role=role,
                    is_active=True,
                    must_change_password=False,
                )
                session.add(user)
                session.flush()
                self.user_ids[email] = user.id

            model_versions = {}
            for variant in ("standard", "thin_file"):
                version = ModelVersion(
                    variant=variant,
                    version_label=f"v1-{variant}",
                    artifact_filename=f"{variant}.pkl",
                    sha256=sha256(variant.encode()).hexdigest(),
                    metadata_json={"variant": variant},
                )
                session.add(version)
                session.flush()
                model_versions[variant] = version.id

            owner_batch = BatchJob(
                user_id=self.user_ids["analyst@example.test"],
                status="completed",
                total_count=1,
                success_count=1,
                failure_count=0,
            )
            other_batch = BatchJob(
                user_id=self.user_ids["other-analyst@example.test"],
                status="completed",
                total_count=1,
                success_count=1,
                failure_count=0,
            )
            session.add_all((owner_batch, other_batch))
            session.flush()
            self.batch_ids = {
                "owner": owner_batch.id,
                "other": other_batch.id,
            }

            fixtures = (
                (
                    "owner-single",
                    "analyst@example.test",
                    "standard",
                    "single",
                    0,
                    None,
                    datetime(2026, 12, 9, 10),
                ),
                (
                    "owner-compare",
                    "analyst@example.test",
                    "thin_file",
                    "compare",
                    1,
                    None,
                    datetime(2026, 12, 10, 10),
                ),
                (
                    "owner-batch",
                    "analyst@example.test",
                    "standard",
                    "batch",
                    1,
                    owner_batch.id,
                    datetime(2026, 12, 10, 11),
                ),
                (
                    "other-single",
                    "other-analyst@example.test",
                    "standard",
                    "single",
                    0,
                    None,
                    datetime(2026, 12, 8, 10),
                ),
                (
                    "risk-single",
                    "risk@example.test",
                    "standard",
                    "single",
                    1,
                    None,
                    datetime(2026, 12, 10, 12),
                ),
                (
                    "other-batch",
                    "other-analyst@example.test",
                    "thin_file",
                    "batch",
                    0,
                    other_batch.id,
                    datetime(2026, 12, 10, 13),
                ),
            )
            for label, email, variant, source, value, batch_id, created_at in fixtures:
                self.prediction_ids[label] = self._add_prediction(
                    session,
                    user_id=self.user_ids[email],
                    model_version_id=model_versions[variant],
                    variant=variant,
                    source=source,
                    prediction=value,
                    batch_job_id=batch_id,
                    created_at=created_at,
                    applicant_hash=sha256(label.encode()).hexdigest(),
                )
            session.commit()

    def _add_prediction(
        self,
        session,
        *,
        user_id,
        model_version_id,
        variant,
        source,
        prediction,
        batch_job_id,
        created_at,
        applicant_hash,
    ):
        application = Application(
            applicant_hash=applicant_hash,
            submitted_by_user_id=user_id,
        )
        session.add(application)
        session.flush()
        record = Prediction(
            application_id=application.id,
            scored_by_user_id=user_id,
            batch_job_id=batch_job_id,
            model_version_id=model_version_id,
            source=source,
            variant=variant,
            default_probability=0.75 if prediction else 0.25,
            decision_threshold=0.5,
            prediction=prediction,
            reason_codes=[
                {
                    "feature": "AMT_CREDIT",
                    "shap_value": 0.2,
                    "effect": "increases_risk",
                }
            ],
            created_at=created_at,
        )
        session.add(record)
        session.flush()
        return record.id

    def authorization(self, email: str) -> dict[str, str]:
        with self.session_factory() as session:
            user = session.get(User, self.user_ids[email])
            token, _ = mint_access_token(user)
        return {"Authorization": f"Bearer {token}"}

    def test_prediction_history_filters_and_paginates_only_analyst_owned_rows(self):
        headers = self.authorization("analyst@example.test")
        first_page = self.client.get(
            "/predictions?page=1&page_size=2",
            headers=headers,
        )
        self.assertEqual(first_page.status_code, 200)
        payload = first_page.json()
        self.assertEqual(payload["total"], 3)
        self.assertEqual(payload["total_pages"], 2)
        self.assertEqual(len(payload["items"]), 2)

        second_page = self.client.get(
            "/predictions?page=2&page_size=2",
            headers=headers,
        )
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(len(second_page.json()["items"]), 1)

        filtered = self.client.get(
            "/predictions?variant=thin_file&prediction=1",
            headers=headers,
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.json()["total"], 1)
        self.assertEqual(filtered.json()["items"][0]["source"], "compare")

        searched = self.client.get(
            f"/predictions?query={self.prediction_ids['owner-single'].hex[:12]}",
            headers=headers,
        )
        self.assertEqual(searched.status_code, 200)
        self.assertEqual(searched.json()["total"], 1)

        date_filtered = self.client.get(
            "/predictions?created_from=2026-12-10T00:00:00",
            headers=headers,
        )
        self.assertEqual(date_filtered.status_code, 200)
        self.assertEqual(date_filtered.json()["total"], 2)

    def test_prediction_detail_hides_other_analysts_records_and_allows_risk_manager(self):
        owner_headers = self.authorization("analyst@example.test")
        own = self.client.get(
            f"/predictions/{self.prediction_ids['owner-single']}",
            headers=owner_headers,
        )
        self.assertEqual(own.status_code, 200)
        self.assertEqual(len(own.json()["reasons"]), 1)
        self.assertEqual(own.json()["version"], "v1-standard")

        foreign = self.client.get(
            f"/predictions/{self.prediction_ids['other-single']}",
            headers=owner_headers,
        )
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(foreign.json()["detail"], "History record not found.")

        risk_manager = self.client.get(
            f"/predictions/{self.prediction_ids['other-single']}",
            headers=self.authorization("risk@example.test"),
        )
        self.assertEqual(risk_manager.status_code, 200)
        manager_history = self.client.get(
            "/predictions",
            headers=self.authorization("risk@example.test"),
        )
        self.assertEqual(manager_history.status_code, 200)
        self.assertEqual(manager_history.json()["total"], 6)

        admin = self.client.get(
            "/predictions",
            headers=self.authorization("admin@example.test"),
        )
        self.assertEqual(admin.status_code, 403)

    def test_batch_detail_is_owner_scoped_and_available_to_risk_manager(self):
        owner = self.client.get(
            f"/batch/{self.batch_ids['owner']}",
            headers=self.authorization("analyst@example.test"),
        )
        self.assertEqual(owner.status_code, 200)
        self.assertEqual(owner.json()["success_count"], 1)
        self.assertEqual(len(owner.json()["predictions"]), 1)

        foreign = self.client.get(
            f"/batch/{self.batch_ids['other']}",
            headers=self.authorization("analyst@example.test"),
        )
        self.assertEqual(foreign.status_code, 404)

        risk_manager = self.client.get(
            f"/batch/{self.batch_ids['other']}",
            headers=self.authorization("risk@example.test"),
        )
        self.assertEqual(risk_manager.status_code, 200)

        admin = self.client.get(
            f"/batch/{self.batch_ids['owner']}",
            headers=self.authorization("admin@example.test"),
        )
        self.assertEqual(admin.status_code, 403)

    def test_invalid_date_range_is_rejected(self):
        response = self.client.get(
            "/predictions?created_from=2026-12-11T00:00:00&created_to=2026-12-10T00:00:00",
            headers=self.authorization("analyst@example.test"),
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
