"""Repeated stratified-CV benchmark for the application-table research models."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from typing import Any

import catboost
import lightgbm
import numpy as np
import pandas as pd
import sklearn
import xgboost
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from .model_evaluation import evaluate_probabilities
from .preprocessing import build_preprocessor, prepare_features_target
from .splits import DEFAULT_RANDOM_SEED, sha256_file

CV_SPLITS = 3
CV_REPEATS = 2
METRICS = {
    "roc_auc": "roc_auc",
    "pr_auc": "pr_auc_average_precision",
    "ks": "ks_statistic",
    "brier": "brier_score",
}


def _json_safe(value: Any) -> Any:
    """Convert model parameter values to strict JSON-compatible values."""
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, np.generic):
        return _json_safe(value.item())
    if isinstance(value, float) and not isfinite(value):
        return None
    return value


def build_benchmark_models() -> dict[str, Pipeline]:
    """Build fixed-configuration model pipelines for a controlled comparison."""
    models: dict[str, Pipeline] = {
        "logistic_regression": Pipeline(
            steps=[
                ("preprocessing", build_preprocessor()),
                (
                    "classifier",
                    LogisticRegression(
                        C=0.1,
                        solver="liblinear",
                        max_iter=1000,
                        random_state=DEFAULT_RANDOM_SEED,
                    ),
                ),
            ]
        ),
        "random_forest": Pipeline(
            steps=[
                ("preprocessing", build_preprocessor()),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=100,
                        max_depth=12,
                        max_features="sqrt",
                        min_samples_leaf=10,
                        max_samples=0.5,
                        n_jobs=1,
                        random_state=DEFAULT_RANDOM_SEED,
                    ),
                ),
            ]
        ),
        "xgboost": Pipeline(
            steps=[
                ("preprocessing", build_preprocessor()),
                (
                    "classifier",
                    XGBClassifier(
                        n_estimators=250,
                        learning_rate=0.05,
                        max_depth=5,
                        subsample=0.9,
                        colsample_bytree=0.9,
                        eval_metric="logloss",
                        tree_method="hist",
                        n_jobs=1,
                        random_state=DEFAULT_RANDOM_SEED,
                        verbosity=0,
                    ),
                ),
            ]
        ),
        "lightgbm": Pipeline(
            steps=[
                ("preprocessing", build_preprocessor()),
                (
                    "classifier",
                    LGBMClassifier(
                        n_estimators=250,
                        learning_rate=0.05,
                        num_leaves=15,
                        random_state=DEFAULT_RANDOM_SEED,
                        n_jobs=1,
                        verbosity=-1,
                    ),
                ),
            ]
        ),
        "catboost": Pipeline(
            steps=[
                ("preprocessing", build_preprocessor()),
                (
                    "classifier",
                    CatBoostClassifier(
                        iterations=250,
                        learning_rate=0.05,
                        depth=6,
                        loss_function="Logloss",
                        random_seed=DEFAULT_RANDOM_SEED,
                        thread_count=1,
                        verbose=False,
                        allow_writing_files=False,
                    ),
                ),
            ]
        ),
    }
    return models


def summarize_fold_results(fold_results: pd.DataFrame) -> pd.DataFrame:
    """Calculate model-wise means and sample standard deviations across folds."""
    required_columns = {"model", "fit_seconds", *METRICS.keys()}
    if fold_results.empty or not required_columns.issubset(fold_results.columns):
        raise ValueError("Fold results are empty or missing required metric columns.")

    summaries: list[dict[str, Any]] = []
    for model_name, rows in fold_results.groupby("model", sort=False):
        summary: dict[str, Any] = {
            "model": model_name,
            "fold_count": int(len(rows)),
        }
        for metric in METRICS:
            values = rows[metric].to_numpy(dtype=np.float64)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {metric} values found for {model_name}.")
            summary[f"{metric}_mean"] = float(np.mean(values))
            summary[f"{metric}_std"] = float(np.std(values, ddof=1))
        fit_seconds = rows["fit_seconds"].to_numpy(dtype=np.float64)
        if not np.isfinite(fit_seconds).all() or (fit_seconds < 0).any():
            raise ValueError(f"Invalid fit duration values found for {model_name}.")
        summary["fit_seconds_mean"] = float(np.mean(fit_seconds))
        summary["fit_seconds_total"] = float(np.sum(fit_seconds))
        summaries.append(summary)

    return pd.DataFrame(summaries).sort_values(
        "pr_auc_mean",
        ascending=False,
        ignore_index=True,
    )


def run_repeated_cv(
    project_root: Path,
    *,
    n_splits: int = CV_SPLITS,
    n_repeats: int = CV_REPEATS,
    random_seed: int = DEFAULT_RANDOM_SEED,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Compare fixed model configurations using training-split rows only."""
    if n_splits < 2:
        raise ValueError("n_splits must be at least 2.")
    if n_repeats < 2:
        raise ValueError("n_repeats must be at least 2 for repeated CV.")

    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    for path in (data_path, indices_path, split_metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required benchmark input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the dataset used to create the split.")
    if sha256_file(indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")

    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")
    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
    training_frame = frame.iloc[train_indices]
    X_train, y_train = prepare_features_target(training_frame)

    models = build_benchmark_models()
    cross_validator = RepeatedStratifiedKFold(
        n_splits=n_splits,
        n_repeats=n_repeats,
        random_state=random_seed,
    )
    fold_count = n_splits * n_repeats
    fold_results: list[dict[str, Any]] = []
    model_parameters: dict[str, dict[str, Any]] = {}

    for model_name, pipeline in models.items():
        model_parameters[model_name] = _json_safe(
            pipeline.named_steps["classifier"].get_params(deep=False)
        )

    for fold_index, (fit_indices, validation_indices) in enumerate(
        cross_validator.split(X_train, y_train),
        start=1,
    ):
        X_fit = X_train.iloc[fit_indices]
        X_validation = X_train.iloc[validation_indices]
        y_fit = y_train.iloc[fit_indices]
        y_validation = y_train.iloc[validation_indices]
        preprocessor = build_preprocessor()
        preprocessing_start = time.perf_counter()
        X_fit_transformed = preprocessor.fit_transform(X_fit, y_fit)
        X_validation_transformed = preprocessor.transform(X_validation)
        preprocessing_seconds = time.perf_counter() - preprocessing_start
        repeat = (fold_index - 1) // n_splits + 1
        fold = (fold_index - 1) % n_splits + 1

        for model_name, pipeline in models.items():
            classifier = clone(pipeline.named_steps["classifier"])
            fit_start = time.perf_counter()
            classifier.fit(X_fit_transformed, y_fit)
            fit_seconds = time.perf_counter() - fit_start
            probabilities = classifier.predict_proba(X_validation_transformed)[:, 1]
            metrics = evaluate_probabilities(
                y_validation,
                probabilities,
            )
            fold_results.append(
                {
                    "model": model_name,
                    "repeat": repeat,
                    "fold": fold,
                    "preprocessing_seconds": preprocessing_seconds,
                    "fit_seconds": fit_seconds,
                    "roc_auc": metrics["roc_auc"],
                    "pr_auc": metrics["pr_auc_average_precision"],
                    "ks": metrics["ks_statistic"],
                    "brier": metrics["brier_score"],
                }
            )
            print(
                f"  repeat {repeat}, fold {fold}, {model_name}: "
                f"PR-AUC={metrics['pr_auc_average_precision']:.5f}",
                flush=True,
            )

    fold_frame = pd.DataFrame(fold_results)
    summary_frame = summarize_fold_results(fold_frame)
    output_dir = project_root / "reports" / "model_selection" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    fold_path = output_dir / "repeated_cv_folds.csv"
    summary_path = output_dir / "repeated_cv_summary.csv"
    metadata_path = output_dir / "repeated_cv_metadata.json"
    fold_frame.to_csv(fold_path, index=False)
    summary_frame.to_csv(summary_path, index=False)

    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "split_random_seed": int(split_metadata["random_seed"]),
        "random_seed": random_seed,
        "cv_strategy": "RepeatedStratifiedKFold",
        "cv_splits": n_splits,
        "cv_repeats": n_repeats,
        "fold_count": fold_count,
        "aggregation": "mean and sample standard deviation across fold metrics",
        "timing_note": (
            "fit_seconds measures classifier fitting only; preprocessing is "
            "fit once per fold and recorded as preprocessing_seconds."
        ),
        "selection_metric": "pr_auc",
        "metrics": list(METRICS),
        "train_row_count": int(len(train_indices)),
        "holdout_row_count": int(split_metadata["test_row_count"]),
        "holdout_used_for_model_selection": False,
        "holdout_used_for_evaluation": False,
        "application_test_used": False,
        "model_parameters": model_parameters,
        "models": list(model_parameters),
        "scikit_learn_version": sklearn.__version__,
        "lightgbm_version": lightgbm.__version__,
        "xgboost_version": xgboost.__version__,
        "catboost_version": catboost.__version__,
        "fold_results_file": fold_path.name,
        "summary_file": summary_path.name,
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return fold_frame, summary_frame, metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    _, summary, metadata = run_repeated_cv(project_root)
    print("\nRepeated stratified-CV results (mean and SD):")
    print(summary.to_string(index=False))
    print(
        f"\nSaved {metadata['fold_count']} folds per model under "
        f"{project_root / 'reports' / 'model_selection' / 'v1'}"
    )
    print(f"Holdout used: {metadata['holdout_used_for_evaluation']}")


if __name__ == "__main__":
    main()
