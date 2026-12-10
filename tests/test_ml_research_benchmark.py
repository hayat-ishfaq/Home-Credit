import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from src.ml.preprocessing import build_preprocessor
from src.ml.research_benchmark import (
    build_benchmark_models,
    run_repeated_cv,
    summarize_fold_results,
    _json_safe,
)
from src.ml.splits import create_stratified_split, save_split_indices


class ResearchBenchmarkTests(unittest.TestCase):
    def test_builds_all_ticketed_models_with_fold_local_preprocessing(self):
        models = build_benchmark_models()

        self.assertEqual(
            set(models),
            {"logistic_regression", "random_forest", "xgboost", "lightgbm", "catboost"},
        )
        self.assertTrue(
            all(
                isinstance(pipeline, Pipeline)
                and "preprocessing" in pipeline.named_steps
                and "classifier" in pipeline.named_steps
                for pipeline in models.values()
            )
        )

    def test_summary_reports_mean_and_sample_standard_deviation(self):
        folds = pd.DataFrame(
            [
                {"model": "demo", "fit_seconds": 1.0, "roc_auc": 0.7, "pr_auc": 0.2, "ks": 0.3, "brier": 0.1},
                {"model": "demo", "fit_seconds": 3.0, "roc_auc": 0.9, "pr_auc": 0.4, "ks": 0.5, "brier": 0.3},
            ]
        )

        summary = summarize_fold_results(folds).iloc[0]

        self.assertAlmostEqual(summary["roc_auc_mean"], 0.8)
        self.assertAlmostEqual(summary["roc_auc_std"], np.std([0.7, 0.9], ddof=1))
        self.assertAlmostEqual(summary["pr_auc_mean"], 0.3)
        self.assertEqual(summary["fold_count"], 2)

    def test_model_parameters_are_normalized_for_strict_json(self):
        parameters = _json_safe({"missing": np.nan, "nested": [np.inf]})

        self.assertIsNone(parameters["missing"])
        self.assertIsNone(parameters["nested"][0])
        json.dumps(parameters, allow_nan=False)

    def test_repeated_cv_uses_training_indices_and_writes_aggregate_outputs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            data_dir = root / "data"
            split_dir = root / "reports" / "splits" / "v1"
            data_dir.mkdir()
            split_dir.mkdir(parents=True)

            frame = pd.DataFrame(
                {
                    "SK_ID_CURR": np.arange(60),
                    "TARGET": np.tile([0, 1], 30),
                    "DAYS_BIRTH": np.linspace(-15000, -25000, 60),
                    "DAYS_EMPLOYED": np.linspace(-100, -5000, 60),
                    "AMT_CREDIT": np.linspace(10000, 200000, 60),
                    "CODE_GENDER": np.tile(["F", "M"], 30),
                }
            )
            data_path = data_dir / "application_train.csv"
            frame.to_csv(data_path, index=False)
            train_indices, test_indices = create_stratified_split(frame["TARGET"])
            save_split_indices(
                train_indices,
                test_indices,
                target=frame["TARGET"],
                source_path=data_path,
                output_dir=split_dir,
            )

            demo_models = {
                "demo": Pipeline(
                    steps=[
                        ("preprocessing", build_preprocessor()),
                        ("classifier", LogisticRegression(max_iter=1000)),
                    ]
                )
            }
            with patch(
                "src.ml.research_benchmark.build_benchmark_models",
                return_value=demo_models,
            ):
                folds, summary, metadata = run_repeated_cv(
                    root,
                    n_splits=2,
                    n_repeats=2,
                    random_seed=7,
                )

            self.assertEqual(len(folds), 4)
            self.assertEqual(summary.iloc[0]["fold_count"], 4)
            self.assertFalse(metadata["holdout_used_for_evaluation"])
            self.assertFalse(metadata["application_test_used"])
            json.dumps(metadata, allow_nan=False)
            output_dir = root / "reports" / "model_selection" / "v1"
            self.assertTrue((output_dir / "repeated_cv_folds.csv").is_file())
            self.assertTrue((output_dir / "repeated_cv_summary.csv").is_file())
            self.assertTrue((output_dir / "repeated_cv_metadata.json").is_file())


if __name__ == "__main__":
    unittest.main()
