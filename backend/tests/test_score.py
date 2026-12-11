import os
import unittest
import math
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.db import Base
from backend.app.db.models import (
    AuditLog,
    Application,
    BatchJob,
    ModelVersion,
    Prediction,
    User,
)
from backend.app.db.session import get_session
from backend.app.main import app, form_model_loader, model_loader
from backend.app.security.auth import mint_access_token
from backend.app.security.authorization import validate_route_permissions


class ScoreEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.environment = patch.dict(
            os.environ,
            {"AUTH_JWT_SECRET": "test-auth-secret-with-at-least-32-characters"},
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

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        app.dependency_overrides.pop(get_session, None)
        Base.metadata.drop_all(cls.engine)
        cls.engine.dispose()
        cls.environment.stop()

    def setUp(self):
        Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)
        self.user_ids = {}
        with self.session_factory() as session:
            for role in ("admin", "risk_manager", "analyst"):
                user = User(
                    email=f"{role}@example.test",
                    password_hash="test-only",
                    role=role,
                    is_active=True,
                    must_change_password=False,
                )
                session.add(user)
                session.flush()
                self.user_ids[role] = user.id
            session.commit()

    def authorization(self, role, *, must_change_password=None):
        with self.session_factory() as session:
            user = session.get(User, self.user_ids[role])
            if must_change_password is not None:
                user.must_change_password = must_change_password
                session.commit()
            token, _ = mint_access_token(user)
        return {"Authorization": f"Bearer {token}"}

    def test_score_schema_returns_variant_features_and_types_to_scoring_roles(self):
        for variant in ("standard", "thin_file"):
            response = self.client.get(
                f"/score/schema?variant={variant}",
                headers=self.authorization("analyst"),
            )
            self.assertEqual(response.status_code, 200)
            schema = response.json()
            features = model_loader.metadata["variants"][variant]["input_features"]
            numeric_features = set(schema["numeric_features"])
            categorical_features = set(schema["categorical_features"])
            self.assertEqual(schema["variant"], variant)
            self.assertEqual(schema["features"], features)
            self.assertEqual(numeric_features | categorical_features, set(features))
            self.assertFalse(numeric_features & categorical_features)
            self.assertIn("DAYS_BIRTH", numeric_features)
            self.assertIn("CODE_GENDER", categorical_features)
            self.assertEqual(schema["max_batch_size"], 100)
            self.assertEqual(
                "EXT_SOURCE_1" in features,
                variant == "standard",
            )

        admin = self.client.get(
            "/score/schema?variant=standard",
            headers=self.authorization("admin"),
        )
        unauthenticated = self.client.get("/score/schema?variant=standard")
        self.assertEqual(admin.status_code, 403)
        self.assertEqual(unauthenticated.status_code, 401)

    @staticmethod
    def applicant():
        project_data = (
            __import__("pathlib").Path(__file__).resolve().parents[2]
            / "data"
            / "application_train.csv"
        )
        if not project_data.is_file():
            raise FileNotFoundError("Training CSV is unavailable.")
        import pandas as pd

        frame = pd.read_csv(project_data, nrows=1)
        frame = frame.drop(columns=["TARGET", "SK_ID_CURR"])
        return frame.iloc[0].where(frame.iloc[0].notna(), None).to_dict()

    @staticmethod
    def form_applicant():
        return {
            "AMT_CREDIT": 500000,
            "AMT_GOODS_PRICE": 450000,
            "AMT_INCOME_TOTAL": 250000,
            "DAYS_EMPLOYED": -1461,
            "NAME_EDUCATION_TYPE": "Higher education",
            "OCCUPATION_TYPE": "Core staff",
            "ORGANIZATION_TYPE": "Business Entity Type 3",
            "NAME_HOUSING_TYPE": "House / apartment",
            "EXT_SOURCE_1": 0.62,
            "DAYS_BIRTH": -12419,
            "CODE_GENDER": "F",
            "FLAG_OWN_CAR": "Y",
            "NAME_FAMILY_STATUS": "Married",
            "DAYS_ID_PUBLISH": -1096,
        }

    def test_predict_scores_the_compact_form_model_and_records_history(self):
        response = self.client.post(
            "/predict",
            json={"applicant": self.form_applicant()},
            headers=self.authorization("analyst"),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["variant"], "standard")
        self.assertEqual(payload["model_version"], form_model_loader.metadata["version"])
        self.assertGreaterEqual(payload["default_probability"], 0.0)
        self.assertLessEqual(payload["default_probability"], 1.0)
        self.assertEqual(payload["decision_threshold"], 0.5)
        self.assertGreaterEqual(len(payload["reasons"]), 1)

        with self.session_factory() as session:
            prediction = session.scalar(select(Prediction))
            model_version = session.get(ModelVersion, prediction.model_version_id)
            self.assertEqual(prediction.source, "single")
            self.assertEqual(prediction.scored_by_user_id, self.user_ids["analyst"])
            self.assertTrue(model_version.version_label.startswith("app_input_v1-"))

    def test_predict_rejects_invalid_form_payloads_and_requires_auth(self):
        headers = self.authorization("analyst")
        invalid_applicant = self.form_applicant()
        invalid_applicant["AMT_CREDIT"] = -1
        unknown_category_applicant = self.form_applicant()
        unknown_category_applicant["CODE_GENDER"] = "unknown"

        for applicant in (invalid_applicant, unknown_category_applicant):
            with self.subTest(applicant=applicant):
                response = self.client.post(
                    "/predict",
                    json={"applicant": applicant},
                    headers=headers,
                )
                self.assertEqual(response.status_code, 422)

        unauthenticated = self.client.post(
            "/predict",
            json={"applicant": self.form_applicant()},
        )
        self.assertEqual(unauthenticated.status_code, 401)

    def test_compact_comparison_permissions_and_matched_scores(self):
        applicant = self.form_applicant()
        for path in ["/predict", "/predict/compare"]:
            response = self.client.post(path, json={"applicant": applicant},
                                        headers=self.authorization("admin"))
            self.assertEqual(response.status_code, 403)
        headers = self.authorization("risk_manager")
        response = self.client.post("/predict/compare", json={"applicant": applicant}, headers=headers)
        self.assertEqual(response.status_code, 200)
        for variant, score in response.json().items():
            single = self.client.post("/predict", headers=headers,
                                      json={"variant": variant, "applicant": applicant})
            self.assertEqual(single.json(), score)
        with self.session_factory() as session:
            records = session.scalars(select(Prediction).where(Prediction.source == "compare")).all()
            self.assertEqual({r.variant for r in records}, {"standard", "thin_file"})

    def test_score_rejects_extra_top_level_fields(self):
        response = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": {}, "unexpected": True},
            headers=self.authorization("analyst"),
        )
        self.assertEqual(response.status_code, 422)

    def test_score_accepts_complete_applicant_dictionary(self):
        try:
            applicant = self.applicant()
        except FileNotFoundError:
            self.skipTest("Training CSV is unavailable.")

        response = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": applicant},
            headers=self.authorization("analyst"),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn(payload["variant"], {"standard", "thin_file"})
        self.assertEqual(payload["model_version"], model_loader.metadata["version"])
        self.assertGreaterEqual(payload["default_probability"], 0.0)
        self.assertLessEqual(payload["default_probability"], 1.0)
        self.assertGreaterEqual(len(payload["reasons"]), 1)
        self.assertLessEqual(len(payload["reasons"]), 5)
        for reason in payload["reasons"]:
            self.assertIn(reason["effect"], {"increases_risk", "decreases_risk"})
            self.assertTrue(math.isfinite(reason["shap_value"]))
        with self.session_factory() as session:
            predictions = session.scalars(select(Prediction)).all()
            applications = session.scalars(select(Application)).all()
            self.assertEqual(len(predictions), 1)
            self.assertEqual(predictions[0].source, "single")
            self.assertEqual(predictions[0].scored_by_user_id, self.user_ids["analyst"])
            self.assertEqual(len(applications), 1)
            self.assertEqual(len(applications[0].applicant_hash), 64)

    def test_compare_returns_standard_and_thin_file_scores(self):
        try:
            applicant = self.applicant()
        except FileNotFoundError:
            self.skipTest("Training CSV is unavailable.")

        response = self.client.post(
            "/score/compare",
            json={"applicant": applicant},
            headers=self.authorization("risk_manager"),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(set(payload), {"standard", "thin_file"})
        self.assertEqual(payload["standard"]["variant"], "standard")
        self.assertEqual(payload["thin_file"]["variant"], "thin_file")
        for variant in ("standard", "thin_file"):
            self.assertEqual(
                payload[variant]["model_version"],
                model_loader.metadata["version"],
            )
            self.assertGreaterEqual(payload[variant]["default_probability"], 0.0)
            self.assertLessEqual(payload[variant]["default_probability"], 1.0)
        with self.session_factory() as session:
            predictions = session.scalars(select(Prediction)).all()
            applications = session.scalars(select(Application)).all()
            self.assertEqual(
                {prediction.variant for prediction in predictions},
                {"standard", "thin_file"},
            )
            self.assertTrue(
                all(prediction.source == "compare" for prediction in predictions)
            )
            self.assertEqual(len(applications), 1)

    def test_batch_scores_multiple_applicants(self):
        try:
            applicant = self.applicant()
        except FileNotFoundError:
            self.skipTest("Training CSV is unavailable.")

        headers = self.authorization("analyst")
        response = self.client.post(
            "/score/batch",
            json={"variant": "thin_file", "applicants": [applicant, applicant]},
            headers=headers,
        )

        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual([result["variant"] for result in results], ["thin_file", "thin_file"])
        self.assertTrue(all(result["reasons"] for result in results))
        with self.session_factory() as session:
            job = session.scalar(select(BatchJob))
            predictions = session.scalars(select(Prediction)).all()
            audit_event = session.scalar(select(AuditLog))
            self.assertIsNotNone(job)
            self.assertEqual(job.user_id, self.user_ids["analyst"])
            self.assertEqual(job.total_count, 2)
            self.assertEqual(job.success_count, 2)
            self.assertEqual(len(predictions), 2)
            self.assertTrue(
                all(prediction.batch_job_id == job.id for prediction in predictions)
            )
            self.assertIsNotNone(audit_event)
            self.assertEqual(audit_event.action, "batch.scoring.succeeded")
            self.assertEqual(audit_event.target, str(job.id))
            self.assertEqual(
                audit_event.details,
                {"variant": "thin_file", "applicant_count": 2},
            )
            self.assertTrue(audit_event.ip_address)

        history = self.client.get(f"/batch/{job.id}", headers=headers)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json()["predictions"]), 2)

    def test_batch_rejects_empty_and_oversized_requests(self):
        headers = self.authorization("risk_manager")
        empty_response = self.client.post(
            "/score/batch",
            json={"applicants": []},
            headers=headers,
        )
        oversized_response = self.client.post(
            "/score/batch",
            json={"applicants": [{}] * 101},
            headers=headers,
        )

        self.assertEqual(empty_response.status_code, 422)
        self.assertEqual(oversized_response.status_code, 422)

    def test_failed_batch_scoring_is_audited_without_applicant_values(self):
        response = self.client.post(
            "/score/batch",
            json={"variant": "thin_file", "applicants": [{}]},
            headers=self.authorization("analyst"),
        )
        self.assertEqual(response.status_code, 422)

        with self.session_factory() as session:
            event = session.scalar(select(AuditLog))
        self.assertIsNotNone(event)
        self.assertEqual(event.action, "batch.scoring.failed")
        self.assertEqual(event.target, "batch")
        self.assertEqual(event.details, {"variant": "thin_file", "applicant_count": 1})
        self.assertTrue(event.ip_address)

    def test_scoring_routes_allow_risk_roles_and_deny_admin(self):
        try:
            applicant = self.applicant()
        except FileNotFoundError:
            self.skipTest("Training CSV is unavailable.")

        requests = (
            ("/score", {"variant": "standard", "applicant": applicant}),
            ("/score/compare", {"applicant": applicant}),
            ("/score/batch", {"applicants": [applicant]}),
        )
        for role in ("risk_manager", "analyst"):
            headers = self.authorization(role)
            for path, body in requests:
                with self.subTest(role=role, path=path):
                    self.assertEqual(
                        self.client.post(path, json=body, headers=headers).status_code,
                        200,
                    )

        admin_headers = self.authorization("admin")
        for path, body in requests:
            with self.subTest(role="admin", path=path):
                self.assertEqual(
                    self.client.post(path, json=body, headers=admin_headers).status_code,
                    403,
                )

    def test_scoring_requires_auth_and_forced_password_change(self):
        request_body = {"variant": "standard", "applicant": {}}
        self.assertEqual(
            self.client.post("/score", json=request_body).status_code,
            401,
        )
        forced_change_headers = self.authorization(
            "analyst",
            must_change_password=True,
        )
        self.assertEqual(
            self.client.post(
                "/score",
                json=request_body,
                headers=forced_change_headers,
            ).status_code,
            403,
        )

    def test_role_changes_apply_to_an_existing_access_token(self):
        headers = self.authorization("analyst")
        with self.session_factory() as session:
            user = session.get(User, self.user_ids["analyst"])
            user.role = "admin"
            session.commit()

        response = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": {}},
            headers=headers,
        )
        self.assertEqual(response.status_code, 403)

    def test_unannotated_api_routes_fail_permission_validation(self):
        from fastapi.routing import APIRoute

        unprotected_route = APIRoute(
            "/unprotected",
            endpoint=lambda: None,
            methods=["GET"],
        )
        with self.assertRaisesRegex(RuntimeError, "must declare exactly one access policy"):
            validate_route_permissions([unprotected_route])

    def test_health_is_explicitly_public(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)

    def test_frontend_origin_can_make_credentialed_api_requests(self):
        response = self.client.options(
            "/auth/refresh",
            headers={
                "Origin": "http://127.0.0.1:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"],
            "http://127.0.0.1:3000",
        )
        self.assertEqual(response.headers["access-control-allow-credentials"], "true")

        untrusted_response = self.client.options(
            "/auth/refresh",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "POST",
            },
        )
        self.assertNotIn(
            "access-control-allow-origin",
            untrusted_response.headers,
        )

    def test_api_documentation_requires_an_account(self):
        self.assertEqual(self.client.get("/docs").status_code, 401)
        self.assertEqual(
            self.client.get("/docs", headers=self.authorization("admin")).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                "/openapi.json",
                headers=self.authorization("analyst"),
            ).status_code,
            200,
        )

    def test_model_information_returns_metrics_and_calibration_to_account_roles(self):
        self.assertEqual(self.client.get("/models").status_code, 401)

        for role in ("admin", "risk_manager", "analyst"):
            with self.subTest(role=role):
                response = self.client.get(
                    "/models",
                    headers=self.authorization(role),
                )
                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertEqual(
                    payload["version"],
                    model_loader.metadata["version"],
                )
                self.assertEqual(set(payload["variants"]), {"standard", "thin_file"})
                self.assertIn("roc_auc", payload["variants"]["standard"])
                self.assertGreater(len(payload["calibration_curve"]), 0)

    def test_model_information_fails_closed_on_invalid_report_metrics(self):
        with patch(
            "backend.app.routers.model_info._require_float",
            return_value=1.2,
        ):
            response = self.client.get(
                "/models",
                headers=self.authorization("admin"),
            )
        self.assertEqual(response.status_code, 503)

    def test_fairness_information_is_limited_to_admin_and_risk_manager(self):
        self.assertEqual(self.client.get("/fairness").status_code, 401)

        for role in ("admin", "risk_manager"):
            with self.subTest(role=role):
                response = self.client.get(
                    "/fairness",
                    headers=self.authorization(role),
                )
                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertEqual(payload["holdout_row_count"], 61503)
                self.assertGreater(len(payload["group_metrics"]), 0)
                self.assertGreater(len(payload["gap_summaries"]), 0)

        self.assertEqual(
            self.client.get(
                "/fairness",
                headers=self.authorization("analyst"),
            ).status_code,
            403,
        )


if __name__ == "__main__":
    unittest.main()
