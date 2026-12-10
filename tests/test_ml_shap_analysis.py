import unittest

import numpy as np
import pandas as pd

from src.ml.shap_analysis import (
    aggregate_shap_by_input_feature,
    calculate_rank_stability,
    normalize_shap_values,
    summarize_feature_ranks,
)


class ShapAnalysisTests(unittest.TestCase):
    def test_normalizes_binary_class_output_and_rejects_bad_shapes(self):
        values = np.arange(12, dtype=float).reshape(2, 2, 3)
        with self.assertRaisesRegex(ValueError, "unsupported class dimension"):
            normalize_shap_values(values, row_count=2, feature_count=2)

        binary_values = np.arange(8, dtype=float).reshape(2, 2, 2)
        normalized = normalize_shap_values(
            binary_values,
            row_count=2,
            feature_count=2,
        )
        np.testing.assert_array_equal(normalized, binary_values[:, :, 1])

        with self.assertRaisesRegex(ValueError, "feature schema"):
            normalize_shap_values(
                np.ones((2, 3)),
                row_count=2,
                feature_count=2,
            )

    def test_aggregates_one_hot_and_engineered_contributions_to_input_fields(self):
        values = np.array([[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]])
        transformed_features = [
            "numeric__AMT_CREDIT",
            "categorical__CODE_GENDER_F",
            "categorical__CODE_GENDER_M",
            "numeric__AGE_YEARS",
            "numeric__EMPLOYED_YEARS",
            "numeric__DAYS_EMPLOYED_ANOMALY",
            "numeric__missingindicator_AMT_CREDIT",
        ]

        grouped, names = aggregate_shap_by_input_feature(
            values,
            transformed_features,
            ["AMT_CREDIT", "CODE_GENDER", "DAYS_BIRTH", "DAYS_EMPLOYED"],
        )

        self.assertEqual(names, ["AMT_CREDIT", "CODE_GENDER", "DAYS_BIRTH", "DAYS_EMPLOYED"])
        np.testing.assert_array_equal(grouped, [[8.0, 5.0, 4.0, 11.0]])

    def test_rejects_unmapped_transformed_features(self):
        with self.assertRaisesRegex(ValueError, "Cannot map transformed feature"):
            aggregate_shap_by_input_feature(
                np.ones((1, 1)),
                ["numeric__UNKNOWN"],
                ["AMT_CREDIT"],
            )

    def test_summarizes_ranks_and_pairwise_stability(self):
        rows = []
        rankings = [
            {"A": 1, "B": 2, "C": 3},
            {"A": 1, "B": 3, "C": 2},
            {"A": 3, "B": 2, "C": 1},
        ]
        for run, ranking in enumerate(rankings):
            for feature, rank in ranking.items():
                rows.append(
                    {
                        "seed": 10 + run,
                        "fold": 1,
                        "feature": feature,
                        "mean_abs_shap": 1.0 / rank,
                        "rank": rank,
                    }
                )
        run_importance = pd.DataFrame(rows)

        summary = summarize_feature_ranks(run_importance).set_index("feature")
        stability = calculate_rank_stability(run_importance)

        self.assertEqual(summary.loc["A", "top_10_frequency"], 1.0)
        self.assertEqual(summary.loc["A", "run_count"], 3)
        self.assertEqual(len(stability), 3)
        self.assertAlmostEqual(stability.iloc[0]["spearman_rank_correlation"], 0.5)
        self.assertEqual(stability.iloc[0]["top_10_overlap"], 3)

    def test_rejects_duplicate_feature_ranks_for_same_run(self):
        frame = pd.DataFrame(
            [
                {"seed": 1, "fold": 1, "feature": "A", "mean_abs_shap": 1.0, "rank": 1},
                {"seed": 1, "fold": 1, "feature": "A", "mean_abs_shap": 0.5, "rank": 2},
            ]
        )
        with self.assertRaisesRegex(ValueError, "one rank per seed/fold"):
            summarize_feature_ranks(frame)


if __name__ == "__main__":
    unittest.main()
