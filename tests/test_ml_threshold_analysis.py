import unittest

import numpy as np

from src.ml.threshold_analysis import optimal_threshold, threshold_metrics


class ThresholdAnalysisTests(unittest.TestCase):
    def test_threshold_metrics_confusion_matrix_and_cost(self):
        labels = np.array([0, 0, 1, 1])
        probabilities = np.array([0.1, 0.7, 0.4, 0.9])

        metrics = threshold_metrics(
            labels,
            probabilities,
            threshold=0.5,
            false_positive_cost=1.0,
            false_negative_cost=5.0,
        )

        self.assertEqual(metrics["confusion_matrix"], [[1, 1], [1, 1]])
        self.assertEqual(metrics["total_cost"], 6.0)
        self.assertEqual(metrics["cost_per_applicant"], 1.5)

    def test_optimal_threshold_ties_choose_lowest_threshold(self):
        labels = np.array([0, 1])
        probabilities = np.array([0.5, 0.5])
        thresholds = (0.1, 0.2, 0.3)

        best = optimal_threshold(
            labels,
            probabilities,
            thresholds,
            false_positive_cost=1.0,
            false_negative_cost=1.0,
        )

        self.assertEqual(best["threshold"], 0.1)

    def test_threshold_metrics_reject_invalid_inputs(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            threshold_metrics(
                np.array([0, 1]),
                np.array([0.2, 1.2]),
                threshold=0.5,
            )


if __name__ == "__main__":
    unittest.main()
