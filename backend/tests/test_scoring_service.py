import unittest
from unittest.mock import patch

import numpy as np

from backend.app.schemas.score import BatchScoreRequest, ReasonCode, ScoreRequest
from backend.app.services.scoring import ScoringService


class FakeModel:
    def __init__(self, probability):
        self.probability = probability
        self.received_features = None

    def predict_proba(self, frame):
        self.received_features = frame.copy()
        return np.array([[1.0 - self.probability, self.probability]])


class FakeModelLoader:
    def __init__(self):
        self.metadata = {
            "version": "test-v1",
            "variants": {
                "standard": {
                    "input_features": ["EXT_SOURCE_1", "AMT_CREDIT"],
                },
                "thin_file": {
                    "input_features": ["AMT_CREDIT"],
                },
            }
        }
        self.models = {
            "standard": FakeModel(0.2),
            "thin_file": FakeModel(0.4),
        }

    def get(self, variant):
        return self.models[variant]


class ScoringServiceTests(unittest.TestCase):
    def test_compare_scores_same_applicant_with_expected_feature_sets(self):
        loader = FakeModelLoader()
        service = ScoringService(loader)
        applicant = {"EXT_SOURCE_1": 0.8, "AMT_CREDIT": 1000.0}
        reasons = [ReasonCode(feature="AMT_CREDIT", shap_value=0.1, effect="increases_risk")]

        with patch.object(ScoringService, "_reason_codes", return_value=reasons):
            scores = service.compare(applicant)

        self.assertEqual(scores.standard.default_probability, 0.2)
        self.assertEqual(scores.thin_file.default_probability, 0.4)
        self.assertEqual(scores.standard.model_version, "test-v1")
        self.assertEqual(scores.thin_file.model_version, "test-v1")
        self.assertEqual(
            loader.models["standard"].received_features.columns.tolist(),
            ["EXT_SOURCE_1", "AMT_CREDIT"],
        )
        self.assertEqual(
            loader.models["thin_file"].received_features.columns.tolist(),
            ["AMT_CREDIT"],
        )
        self.assertEqual(applicant["EXT_SOURCE_1"], 0.8)

    def test_thin_file_score_ignores_external_score_values(self):
        loader = FakeModelLoader()
        service = ScoringService(loader)
        request = ScoreRequest(
            variant="thin_file",
            applicant={"EXT_SOURCE_1": 0.8, "AMT_CREDIT": 1000.0},
        )
        reasons = [ReasonCode(feature="AMT_CREDIT", shap_value=0.1, effect="increases_risk")]

        with patch.object(ScoringService, "_reason_codes", return_value=reasons):
            score = service.score(request)

        self.assertEqual(score.variant, "thin_file")
        self.assertEqual(score.model_version, "test-v1")
        self.assertEqual(
            loader.models["thin_file"].received_features.columns.tolist(),
            ["AMT_CREDIT"],
        )

    def test_thin_file_score_rejects_unexpected_non_external_features(self):
        service = ScoringService(FakeModelLoader())

        with self.assertRaisesRegex(ValueError, "Unexpected applicant features"):
            service.score(
                ScoreRequest(
                    variant="thin_file",
                    applicant={
                        "EXT_SOURCE_1": 0.8,
                        "AMT_CREDIT": 1000.0,
                        "NOT_A_FEATURE": 1.0,
                    },
                )
            )

    def test_batch_scores_each_applicant_with_the_selected_variant(self):
        loader = FakeModelLoader()
        service = ScoringService(loader)
        applicant = {"EXT_SOURCE_1": 0.8, "AMT_CREDIT": 1000.0}
        request = BatchScoreRequest(
            variant="standard",
            applicants=[dict(applicant), dict(applicant)],
        )
        reasons = [ReasonCode(feature="AMT_CREDIT", shap_value=0.1, effect="increases_risk")]

        with patch.object(ScoringService, "_reason_codes", return_value=reasons):
            batch = service.score_batch(request)

        self.assertEqual(len(batch.results), 2)
        self.assertEqual([result.variant for result in batch.results], ["standard", "standard"])
        self.assertEqual(
            [result.default_probability for result in batch.results],
            [0.2, 0.2],
        )


if __name__ == "__main__":
    unittest.main()
