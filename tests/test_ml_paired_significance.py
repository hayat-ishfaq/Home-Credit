import unittest

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

from src.ml.paired_significance import (
    analyze_paired_folds,
    corrected_resampled_t_test,
    holm_adjust,
)


class PairedSignificanceTests(unittest.TestCase):
    def test_corrected_resampled_t_test_uses_fold_dependence_adjustment(self):
        differences = np.array([0.01, 0.02, -0.01, 0.03, 0.02, 0.00])
        result = corrected_resampled_t_test(differences, n_splits=3)
        expected_se = np.std(differences, ddof=1) * np.sqrt((1 / 6) + (1 / 2))
        expected_t = np.mean(differences) / expected_se

        self.assertAlmostEqual(result["corrected_standard_error"], expected_se)
        self.assertAlmostEqual(result["t_statistic"], expected_t)
        self.assertAlmostEqual(
            result["p_value"],
            2 * student_t.sf(abs(expected_t), df=5),
        )
        self.assertLess(result["confidence_interval_low"], result["mean_difference"])
        self.assertGreater(result["confidence_interval_high"], result["mean_difference"])

    def test_constant_nonzero_difference_has_finite_serializable_output(self):
        result = corrected_resampled_t_test(np.full(6, 0.01), n_splits=3)

        self.assertIsNone(result["t_statistic"])
        self.assertEqual(result["p_value"], 0.0)
        self.assertEqual(result["confidence_interval_low"], 0.01)
        self.assertEqual(result["confidence_interval_high"], 0.01)

    def test_holm_adjustment_is_monotone_in_sorted_p_value_order(self):
        adjusted = holm_adjust({"first": 0.01, "second": 0.04, "third": 0.03})

        self.assertAlmostEqual(adjusted["first"], 0.03)
        self.assertAlmostEqual(adjusted["third"], 0.06)
        self.assertAlmostEqual(adjusted["second"], 0.06)

    def test_comparisons_pair_identical_folds_and_adjust_primary_p_values(self):
        rows = []
        models = ("xgboost", "catboost", "lightgbm", "logistic_regression", "random_forest")
        for repeat in (1, 2):
            for fold in (1, 2, 3):
                for index, model in enumerate(models):
                    rows.append(
                        {
                            "model": model,
                            "repeat": repeat,
                            "fold": fold,
                            "roc_auc": 0.8 - 0.01 * index,
                            "pr_auc": 0.3 - 0.02 * index,
                            "ks": 0.4 - 0.01 * index,
                            "brier": 0.07 + 0.005 * index,
                        }
                    )

        fold_differences, summary = analyze_paired_folds(pd.DataFrame(rows))

        self.assertEqual(len(fold_differences), 4 * 6 * 4)
        self.assertEqual(len(summary), 4)
        self.assertTrue(summary["pr_auc_p_value_holm"].between(0, 1).all())
        self.assertTrue((summary["pr_auc_mean_difference"] > 0).all())

    def test_rejects_missing_or_duplicate_model_fold_rows(self):
        rows = []
        for repeat in (1, 2):
            for fold in (1, 2, 3):
                for model in ("xgboost", "catboost", "lightgbm", "logistic_regression", "random_forest"):
                    rows.append(
                        {
                            "model": model,
                            "repeat": repeat,
                            "fold": fold,
                            "roc_auc": 0.8,
                            "pr_auc": 0.3,
                            "ks": 0.4,
                            "brier": 0.07,
                        }
                    )
        frame = pd.DataFrame(rows)
        duplicated = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)

        with self.assertRaisesRegex(ValueError, "exactly one score"):
            analyze_paired_folds(duplicated)

        with self.assertRaisesRegex(ValueError, "expected CL-020 model set"):
            analyze_paired_folds(frame.loc[frame["model"] != "catboost"])


if __name__ == "__main__":
    unittest.main()
