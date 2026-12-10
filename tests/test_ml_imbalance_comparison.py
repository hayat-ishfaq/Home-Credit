import unittest

import numpy as np
from scipy import sparse

from src.ml.imbalance_comparison import prepare_strategy_training_data


class ImbalanceComparisonTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.features = sparse.csr_matrix(rng.normal(size=(120, 4)))
        self.target = np.array([0] * 100 + [1] * 20)

    def test_none_and_class_weight_strategies_preserve_training_rows(self):
        unchanged_features, unchanged_labels, no_weight = prepare_strategy_training_data(
            self.features,
            self.target,
            "none",
        )
        weighted_features, weighted_labels, scale_pos_weight = prepare_strategy_training_data(
            self.features,
            self.target,
            "class_weight",
        )

        self.assertEqual(unchanged_features.shape[0], len(self.target))
        self.assertEqual(weighted_features.shape[0], len(self.target))
        np.testing.assert_array_equal(unchanged_labels, self.target)
        np.testing.assert_array_equal(weighted_labels, self.target)
        self.assertIsNone(no_weight)
        self.assertEqual(scale_pos_weight, 5.0)

    def test_smote_and_undersampling_balance_only_the_supplied_fold(self):
        smote_features, smote_labels, _ = prepare_strategy_training_data(
            self.features,
            self.target,
            "smote",
            random_seed=7,
        )
        under_features, under_labels, _ = prepare_strategy_training_data(
            self.features,
            self.target,
            "undersampling",
            random_seed=7,
        )

        self.assertEqual(smote_features.shape[0], 200)
        self.assertEqual(np.bincount(smote_labels).tolist(), [100, 100])
        self.assertEqual(under_features.shape[0], 40)
        self.assertEqual(np.bincount(under_labels).tolist(), [20, 20])

    def test_rejects_unknown_strategies(self):
        with self.assertRaisesRegex(ValueError, "Unknown imbalance strategy"):
            prepare_strategy_training_data(self.features, self.target, "oversample")


if __name__ == "__main__":
    unittest.main()
