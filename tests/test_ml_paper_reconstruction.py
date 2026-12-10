import unittest

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from src.ml.paper_reconstruction import run_training_only_smote


class PaperReconstructionTests(unittest.TestCase):
    def test_preprocessing_and_smote_use_training_rows_only(self):
        rng = np.random.default_rng(42)
        train_features = rng.normal(loc=2.0, scale=1.0, size=(60, 2))
        train_target = np.array([0] * 45 + [1] * 15)
        test_features = rng.normal(loc=100.0, scale=1.0, size=(20, 2))
        test_target = np.array([0] * 16 + [1] * 4)
        features = pd.DataFrame(
            np.vstack((train_features, test_features)),
            columns=["numeric_a", "numeric_b"],
        )
        target = np.concatenate((train_target, test_target))
        train_indices = np.arange(60)
        test_indices = np.arange(60, 80)
        preprocessor = StandardScaler()

        results, context = run_training_only_smote(
            features,
            target,
            train_indices,
            test_indices,
            {"logistic_regression": LogisticRegression(max_iter=1000)},
            preprocessor,
        )

        np.testing.assert_allclose(preprocessor.mean_, train_features.mean(axis=0))
        self.assertEqual(context["preprocessor_fit_rows"], len(train_indices))
        self.assertEqual(context["train_class_counts_after_smote"], {"0": 45, "1": 45})
        self.assertEqual(context["test_class_counts"], {"0": 16, "1": 4})
        self.assertEqual(context["test_row_count"], len(test_indices))
        self.assertEqual(results["logistic_regression"]["test_rows"], len(test_indices))
        self.assertAlmostEqual(
            results["logistic_regression"]["test_positive_rate"],
            0.2,
        )

    def test_rejects_split_indices_that_do_not_partition_the_data(self):
        features = pd.DataFrame({"value": np.arange(20, dtype=float)})
        target = np.array([0] * 15 + [1] * 5)

        with self.assertRaisesRegex(ValueError, "partition every row"):
            run_training_only_smote(
                features,
                target,
                np.arange(15),
                np.arange(10, 20),
                {"logistic_regression": LogisticRegression()},
                StandardScaler(),
            )

    def test_rejects_target_as_a_non_binary_series(self):
        features = pd.DataFrame({"value": np.arange(20, dtype=float)})
        target = np.array([0] * 10 + [1] * 9 + [2])

        with self.assertRaisesRegex(ValueError, "binary labels"):
            run_training_only_smote(
                features,
                target,
                np.arange(10),
                np.arange(10, 20),
                {"logistic_regression": LogisticRegression()},
                StandardScaler(),
            )


if __name__ == "__main__":
    unittest.main()
