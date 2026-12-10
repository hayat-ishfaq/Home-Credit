import unittest

import numpy as np
from scipy import sparse
from sklearn.linear_model import LogisticRegression

from src.ml.base_paper_replication import run_smote_before_split


class BasePaperReplicationTests(unittest.TestCase):
    def test_smote_is_applied_before_a_stratified_split(self):
        rng = np.random.default_rng(42)
        features = rng.normal(size=(120, 4))
        target = np.array([0] * 100 + [1] * 20)
        classifier = LogisticRegression(max_iter=1000)

        results, context = run_smote_before_split(
            sparse.csr_matrix(features),
            target,
            {"logistic_regression": classifier},
            random_seed=7,
        )

        self.assertEqual(context["smote_row_count"], 200)
        self.assertEqual(context["test_row_count"], 40)
        self.assertEqual(context["smote_class_counts"], {"0": 100, "1": 100})
        self.assertAlmostEqual(context["test_positive_rate"], 0.5)
        self.assertGreaterEqual(results["logistic_regression"]["accuracy"], 0)
        self.assertEqual(
            sum(sum(row) for row in results["logistic_regression"]["confusion_matrix"]),
            context["test_row_count"],
        )

    def test_rejects_non_binary_targets(self):
        features = sparse.csr_matrix(np.arange(40, dtype=float).reshape(20, 2))
        target = np.tile([0, 1], 10)
        target[-1] = 2

        with self.assertRaisesRegex(ValueError, "binary labels"):
            run_smote_before_split(
                features,
                target,
                {"logistic_regression": LogisticRegression()},
            )


if __name__ == "__main__":
    unittest.main()
