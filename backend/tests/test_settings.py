"""Cost-setting access, validation, versioning and scoring tests."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.db import Base
from backend.app.db.models import AuditLog, Prediction, Setting, User
from backend.app.db.session import get_session
from backend.app.main import app
from backend.app.routers import settings as settings_router
from backend.app.security.auth import mint_access_token


class CostSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.environment = patch.dict(
            os.environ,
            {"AUTH_JWT_SECRET": "settings-test-secret-at-least-32-characters"},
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
                    email=f"{role}@settings.test",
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

    def test_all_roles_read_defaults_and_only_risk_manager_can_write(self):
        for role in ("admin", "risk_manager", "analyst"):
            response = self.client.get(
                "/settings/cost",
                headers=self.authorization(role),
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["version"], 0)
            self.assertEqual(response.json()["cost_ratio"], 5.0)
            self.assertEqual(response.json()["threshold"], 0.5)

        update = {"cost_ratio": 10.0, "threshold": 0.2}
        risk_manager = self.client.put(
            "/settings/cost",
            json=update,
            headers=self.authorization("risk_manager"),
        )
        self.assertEqual(risk_manager.status_code, 200)
        self.assertEqual(risk_manager.json()["version"], 1)
        self.assertEqual(risk_manager.json()["cost_ratio"], 10.0)
        self.assertEqual(risk_manager.json()["threshold"], 0.2)
        self.assertIsNotNone(risk_manager.json()["updated_at"])
        with self.session_factory() as session:
            event = session.scalar(select(AuditLog))
            self.assertIsNotNone(event)
            self.assertEqual(event.action, "settings.cost.updated")
            self.assertEqual(event.target, "cost_threshold:v1")
            self.assertEqual(event.user_id, self.user_ids["risk_manager"])
            self.assertEqual(
                event.details,
                {"version": 1, "cost_ratio": 10.0, "threshold": 0.2},
            )
            self.assertTrue(event.ip_address)

        for role in ("admin", "analyst"):
            denied = self.client.put(
                "/settings/cost",
                json=update,
                headers=self.authorization(role),
            )
            self.assertEqual(denied.status_code, 403)

        latest = self.client.get(
            "/settings/cost",
            headers=self.authorization("analyst"),
        )
        self.assertEqual(latest.json()["version"], 1)
        self.assertEqual(latest.json()["threshold"], 0.2)

    def test_settings_are_append_only_and_effective_for_scoring(self):
        first = self.client.put(
            "/settings/cost",
            json={"cost_ratio": 5.0, "threshold": 0.31},
            headers=self.authorization("risk_manager"),
        )
        self.assertEqual(first.status_code, 200)
        second = self.client.put(
            "/settings/cost",
            json={"cost_ratio": 10.0, "threshold": 0.27},
            headers=self.authorization("risk_manager"),
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["version"], 2)

        dataset = Path(__file__).resolve().parents[2] / "data" / "application_train.csv"
        if not dataset.is_file():
            self.skipTest("Training CSV is unavailable.")
        import pandas as pd

        frame = pd.read_csv(dataset, nrows=1)
        frame = frame.drop(columns=["TARGET", "SK_ID_CURR"])
        row = frame.iloc[0]
        applicant = row.where(row.notna(), None).to_dict()
        scored = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": applicant},
            headers=self.authorization("analyst"),
        )
        self.assertEqual(scored.status_code, 200)
        self.assertEqual(scored.json()["decision_threshold"], 0.27)
        compared = self.client.post(
            "/score/compare",
            json={"applicant": applicant},
            headers=self.authorization("risk_manager"),
        )
        self.assertEqual(compared.status_code, 200)
        self.assertEqual(compared.json()["standard"]["decision_threshold"], 0.27)
        self.assertEqual(compared.json()["thin_file"]["decision_threshold"], 0.27)
        batch = self.client.post(
            "/score/batch",
            json={"applicants": [applicant]},
            headers=self.authorization("analyst"),
        )
        self.assertEqual(batch.status_code, 200)
        self.assertEqual(batch.json()["results"][0]["decision_threshold"], 0.27)

        with self.session_factory() as session:
            settings = session.scalars(
                select(Setting).where(Setting.key == "cost_threshold").order_by(Setting.version)
            ).all()
            predictions = session.scalars(select(Prediction)).all()
            self.assertEqual([setting.version for setting in settings], [1, 2])
            self.assertEqual(len(predictions), 4)
            self.assertTrue(
                all(prediction.decision_threshold == 0.27 for prediction in predictions)
            )

    def test_invalid_cost_ratio_and_threshold_are_rejected(self):
        headers = self.authorization("risk_manager")
        for payload in (
            {"cost_ratio": 0, "threshold": 0.5},
            {"cost_ratio": 5, "threshold": -0.01},
            {"cost_ratio": 5, "threshold": 1.01},
            {"cost_ratio": 5, "threshold": 0.5, "unexpected": True},
        ):
            with self.subTest(payload=payload):
                response = self.client.put(
                    "/settings/cost",
                    json=payload,
                    headers=headers,
                )
                self.assertEqual(response.status_code, 422)

    def test_settings_require_authentication(self):
        response = self.client.get("/settings/cost")
        self.assertEqual(response.status_code, 401)

    def test_all_roles_read_aggregate_threshold_analysis(self):
        for role in ("admin", "risk_manager", "analyst"):
            for variant, threshold, expected_counts in (
                ("standard", 0.5, (56247, 291, 4688, 277)),
                ("thin_file", 0.5, (56429, 109, 4900, 65)),
            ):
                with self.subTest(role=role, variant=variant):
                    response = self.client.get(
                        f"/settings/cost/analysis?variant={variant}",
                        headers=self.authorization(role),
                    )
                    self.assertEqual(response.status_code, 200)
                    result = response.json()
                    self.assertEqual(result["variant"], variant)
                    self.assertEqual(result["holdout_rows"], 61503)
                    self.assertEqual(len(result["points"]), 99)
                    point = next(
                        row
                        for row in result["points"]
                        if row["threshold"] == threshold
                    )
                    self.assertEqual(
                        (point["tn"], point["fp"], point["fn"], point["tp"]),
                        expected_counts,
                    )
                    self.assertEqual(
                        set(point),
                        {"threshold", "tn", "fp", "fn", "tp"},
                    )

        unauthenticated = self.client.get(
            "/settings/cost/analysis?variant=standard",
        )
        self.assertEqual(unauthenticated.status_code, 401)

    def test_threshold_analysis_rejects_unknown_variant(self):
        response = self.client.get(
            "/settings/cost/analysis?variant=unrecognized",
            headers=self.authorization("risk_manager"),
        )
        self.assertEqual(response.status_code, 422)

    def test_threshold_analysis_fails_closed_on_provenance_mismatch(self):
        metadata = json.loads(
            settings_router.THRESHOLD_ANALYSIS_PATH.read_text(encoding="utf-8")
        )
        metadata["source_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "threshold_analysis.json"
            report_path.write_text(json.dumps(metadata), encoding="utf-8")
            with patch.object(
                settings_router,
                "THRESHOLD_ANALYSIS_PATH",
                report_path,
            ):
                response = self.client.get(
                    "/settings/cost/analysis?variant=standard",
                    headers=self.authorization("risk_manager"),
                )
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
