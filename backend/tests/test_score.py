import unittest
import math

from fastapi.testclient import TestClient

from backend.app.main import app


class ScoreEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)

    def test_score_rejects_extra_top_level_fields(self):
        response = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": {}, "unexpected": True},
        )
        self.assertEqual(response.status_code, 422)

    def test_score_accepts_complete_applicant_dictionary(self):
        project_data = __import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "application_train.csv"
        if not project_data.is_file():
            self.skipTest("Training CSV is unavailable.")

        import pandas as pd
        frame = pd.read_csv(project_data, nrows=1)
        frame = frame.drop(columns=["TARGET", "SK_ID_CURR"])
        applicant = frame.iloc[0].where(frame.iloc[0].notna(), None).to_dict()

        response = self.client.post(
            "/score",
            json={"variant": "standard", "applicant": applicant},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn(payload["variant"], {"standard", "thin_file"})
        self.assertGreaterEqual(payload["default_probability"], 0.0)
        self.assertLessEqual(payload["default_probability"], 1.0)
        self.assertGreaterEqual(len(payload["reasons"]), 1)
        self.assertLessEqual(len(payload["reasons"]), 5)
        for reason in payload["reasons"]:
            self.assertIn(reason["effect"], {"increases_risk", "decreases_risk"})
            self.assertTrue(math.isfinite(reason["shap_value"]))

    def test_compare_returns_standard_and_thin_file_scores(self):
        project_data = __import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "application_train.csv"
        if not project_data.is_file():
            self.skipTest("Training CSV is unavailable.")

        import pandas as pd
        frame = pd.read_csv(project_data, nrows=1)
        frame = frame.drop(columns=["TARGET", "SK_ID_CURR"])
        applicant = frame.iloc[0].where(frame.iloc[0].notna(), None).to_dict()

        response = self.client.post(
            "/score/compare",
            json={"applicant": applicant},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(set(payload), {"standard", "thin_file"})
        self.assertEqual(payload["standard"]["variant"], "standard")
        self.assertEqual(payload["thin_file"]["variant"], "thin_file")
        for variant in ("standard", "thin_file"):
            self.assertGreaterEqual(payload[variant]["default_probability"], 0.0)
            self.assertLessEqual(payload[variant]["default_probability"], 1.0)

    def test_batch_scores_multiple_applicants(self):
        project_data = __import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "application_train.csv"
        if not project_data.is_file():
            self.skipTest("Training CSV is unavailable.")

        import pandas as pd
        frame = pd.read_csv(project_data, nrows=1)
        frame = frame.drop(columns=["TARGET", "SK_ID_CURR"])
        applicant = frame.iloc[0].where(frame.iloc[0].notna(), None).to_dict()

        response = self.client.post(
            "/score/batch",
            json={"variant": "thin_file", "applicants": [applicant, applicant]},
        )

        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual([result["variant"] for result in results], ["thin_file", "thin_file"])
        self.assertTrue(all(result["reasons"] for result in results))

    def test_batch_rejects_empty_and_oversized_requests(self):
        empty_response = self.client.post(
            "/score/batch",
            json={"applicants": []},
        )
        oversized_response = self.client.post(
            "/score/batch",
            json={"applicants": [{}] * 101},
        )

        self.assertEqual(empty_response.status_code, 422)
        self.assertEqual(oversized_response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
