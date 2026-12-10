import unittest

import numpy as np
import pandas as pd

from src.ml.fairness_audit import (
    AGE_LABELS,
    build_sensitive_groups,
    calculate_group_metrics,
    exclude_sensitive_features,
    summarize_fairness_gaps,
)


class FairnessAuditTests(unittest.TestCase):
    def test_builds_gender_and_eda_consistent_age_groups(self):
        frame = pd.DataFrame(
            {
                "CODE_GENDER": ["F", "M", None],
                "DAYS_BIRTH": [-20 * 365.25, -40 * 365.25, -66 * 365.25],
            }
        )

        groups = build_sensitive_groups(frame)

        self.assertEqual(groups["gender"].tolist(), ["F", "M", "(missing)"])
        self.assertEqual(groups["age_band"].tolist(), [AGE_LABELS[0], AGE_LABELS[2], AGE_LABELS[5]])

    def test_calculates_approval_tpr_and_fpr_with_default_risk_rule(self):
        metrics = calculate_group_metrics(
            np.array([0, 0, 1, 1]),
            np.array([0.1, 0.8, 0.3, 0.9]),
            pd.Series(["A", "B", "A", "B"]),
            threshold=0.5,
            model_variant="with_sensitive_features",
            sensitive_attribute="gender",
        ).set_index("group")

        self.assertEqual(metrics.loc["A", "approved_count"], 2)
        self.assertEqual(metrics.loc["A", "approval_rate"], 1.0)
        self.assertEqual(metrics.loc["A", "tpr"], 0.0)
        self.assertEqual(metrics.loc["A", "fpr"], 0.0)
        self.assertEqual(metrics.loc["A", "true_negative"], 1)
        self.assertEqual(metrics.loc["A", "false_negative"], 1)
        self.assertEqual(metrics.loc["B", "approved_count"], 0)
        self.assertEqual(metrics.loc["B", "tpr"], 1.0)
        self.assertEqual(metrics.loc["B", "fpr"], 1.0)
        self.assertEqual(metrics.loc["B", "true_positive"], 1)
        self.assertEqual(metrics.loc["B", "false_positive"], 1)

    def test_excludes_gender_and_masks_age_without_changing_other_inputs(self):
        frame = pd.DataFrame(
            {
                "CODE_GENDER": ["F", "M"],
                "DAYS_BIRTH": [-30_000, -20_000],
                "DAYS_EMPLOYED": [-1_000, -2_000],
                "AMT_CREDIT": [100_000, 200_000],
            }
        )

        reduced = exclude_sensitive_features(frame)

        self.assertNotIn("CODE_GENDER", reduced.columns)
        self.assertTrue(reduced["DAYS_BIRTH"].isna().all())
        np.testing.assert_array_equal(reduced["AMT_CREDIT"], frame["AMT_CREDIT"])
        np.testing.assert_array_equal(reduced["DAYS_EMPLOYED"], frame["DAYS_EMPLOYED"])

    def test_gap_summary_excludes_small_groups_and_compares_model_variants(self):
        rows = []
        for variant, rates in (
            ("with_sensitive_features", {"A": 0.2, "B": 0.8, "XNA": 1.0}),
            ("without_sensitive_features", {"A": 0.3, "B": 0.7, "XNA": 0.0}),
        ):
            for group, rate in rates.items():
                rows.append(
                    {
                        "model_variant": variant,
                        "sensitive_attribute": "gender",
                        "group": group,
                        "applicant_count": 2 if group == "XNA" else 200,
                        "approval_rate": rate,
                        "tpr": rate,
                        "fpr": rate,
                    }
                )

        summary = summarize_fairness_gaps(pd.DataFrame(rows), minimum_group_size=100)
        approval = summary.loc[summary["metric"].eq("approval_rate")].set_index(
            "model_variant"
        )

        self.assertAlmostEqual(approval.loc["with_sensitive_features", "gap_max_minus_min"], 0.6)
        self.assertAlmostEqual(approval.loc["without_sensitive_features", "gap_max_minus_min"], 0.4)
        self.assertAlmostEqual(
            approval.loc["with_sensitive_features", "gap_without_minus_with"],
            -0.2,
        )
        self.assertEqual(
            approval.loc["with_sensitive_features", "excluded_groups"],
            '["XNA"]',
        )

    def test_metrics_reject_invalid_probability_or_group_shapes(self):
        with self.assertRaisesRegex(ValueError, "matching non-empty shapes"):
            calculate_group_metrics(
                np.array([0, 1]),
                np.array([0.2]),
                pd.Series(["A", "B"]),
                model_variant="with_sensitive_features",
                sensitive_attribute="gender",
            )
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            calculate_group_metrics(
                np.array([0, 1]),
                np.array([0.2, 1.1]),
                pd.Series(["A", "B"]),
                model_variant="with_sensitive_features",
                sensitive_attribute="gender",
            )

    def test_tpr_is_undefined_for_groups_without_actual_defaults(self):
        metrics = calculate_group_metrics(
            np.array([0, 0]),
            np.array([0.1, 0.8]),
            pd.Series(["XNA", "XNA"]),
            model_variant="with_sensitive_features",
            sensitive_attribute="gender",
        ).iloc[0]

        self.assertIsNone(metrics["tpr"])
        self.assertEqual(metrics["fpr"], 0.5)


if __name__ == "__main__":
    unittest.main()
