import unittest

import numpy as np
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression

from src.ml.calibration import calibration_curve_points, fit_calibrated_classifier


class CalibrationTests(unittest.TestCase):
    def test_calibration_curve_aggregates_nonempty_bins(self):
        labels = np.array([0, 1, 0, 1, 1])
        probabilities = np.array([0.05, 0.15, 0.25, 0.75, 1.0])

        points = calibration_curve_points(labels, probabilities, n_bins=2)

        self.assertEqual([point["count"] for point in points], [3, 2])
        self.assertEqual(
            [point["observed_default_rate"] for point in points],
            [1 / 3, 1.0],
        )

    def test_calibration_curve_rejects_invalid_probabilities(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            calibration_curve_points(np.array([0, 1]), np.array([0.2, 1.2]))

    def test_sigmoid_calibration_uses_cv_and_keeps_full_training_estimator(self):
        features, labels = make_classification(
            n_samples=120,
            n_features=5,
            n_informative=3,
            n_redundant=0,
            random_state=42,
        )
        X_train = pd.DataFrame(features)
        y_train = pd.Series(labels)
        base_estimator = LogisticRegression(solver="liblinear", random_state=42)
        raw_model = base_estimator.fit(X_train, y_train)

        calibrated = fit_calibrated_classifier(
            LogisticRegression(solver="liblinear", random_state=42),
            X_train,
            y_train,
            random_seed=42,
        )

        self.assertFalse(calibrated.ensemble)
        self.assertEqual(len(calibrated.calibrated_classifiers_), 1)
        fitted_base = calibrated.calibrated_classifiers_[0].estimator
        self.assertTrue(
            np.allclose(
                raw_model.predict_proba(X_train)[:, 1],
                fitted_base.predict_proba(X_train)[:, 1],
                rtol=0,
                atol=1e-12,
            )
        )
        calibrated_probabilities = calibrated.predict_proba(X_train)[:, 1]
        self.assertTrue(np.isfinite(calibrated_probabilities).all())
        self.assertTrue(((calibrated_probabilities >= 0) & (calibrated_probabilities <= 1)).all())


if __name__ == "__main__":
    unittest.main()
