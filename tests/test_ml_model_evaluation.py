import unittest

import numpy as np

from src.ml.model_evaluation import evaluate_probabilities


class ModelEvaluationTests(unittest.TestCase):
    def test_metrics_and_confusion_matrix_use_fixed_threshold(self):
        labels = np.array([0, 0, 1, 1])
        probabilities = np.array([0.1, 0.7, 0.4, 0.9])

        metrics = evaluate_probabilities(labels, probabilities)

        self.assertEqual(metrics["threshold"], 0.5)
        self.assertEqual(metrics["confusion_matrix"], [[1, 1], [1, 1]])
        self.assertAlmostEqual(metrics["accuracy"], 0.5)
        self.assertAlmostEqual(metrics["roc_auc"], 0.75)
        self.assertIn("pr_auc_average_precision", metrics)
        self.assertIn("ks_statistic", metrics)

    def test_metrics_reject_invalid_probabilities(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            evaluate_probabilities(np.array([0, 1]), np.array([0.2, 1.2]))


if __name__ == "__main__":
    unittest.main()
