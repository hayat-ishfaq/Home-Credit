"""Leakage-safe comparison of training-fold imbalance strategies."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import imblearn
import numpy as np
import pandas as pd
import sklearn
import xgboost
from imblearn.over_sampling import SMOTE
from imblearn.under_sampling import RandomUnderSampler
from sklearn.base import clone
from sklearn.model_selection import RepeatedStratifiedKFold

from .model_evaluation import evaluate_probabilities
from .preprocessing import build_preprocessor, prepare_features_target
from .research_benchmark import CV_REPEATS, CV_SPLITS, build_benchmark_models
from .splits import DEFAULT_RANDOM_SEED, sha256_file

STRATEGIES = ("none", "class_weight", "smote", "undersampling")
METRICS = ("roc_auc", "pr_auc", "ks", "brier", "accuracy")


def prepare_strategy_training_data(
    features: Any,
    target: pd.Series | np.ndarray,
    strategy: str,
    *,
    random_seed: int = DEFAULT_RANDOM_SEED,
) -> tuple[Any, np.ndarray, float | None]:
    """Apply one imbalance strategy to a training fold, never its validation fold."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown imbalance strategy: {strategy!r}")

    labels = np.asarray(target)
    if labels.ndim != 1 or features.shape[0] != labels.size:
        raise ValueError("Features and target must contain the same number of rows.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Target must contain only the binary labels 0 and 1.")

    counts = np.bincount(labels.astype(np.int8), minlength=2)
    if not counts[0] or not counts[1]:
        raise ValueError("Both classes must be present in each training fold.")

    if strategy == "none":
        return features, labels, None
    if strategy == "class_weight":
        return features, labels, float(counts[0] / counts[1])
    if strategy == "smote":
        sampled_features, sampled_labels = SMOTE(random_state=random_seed).fit_resample(
            features,
            labels,
        )
    else:
        sampled_features, sampled_labels = RandomUnderSampler(
            random_state=random_seed,
        ).fit_resample(features, labels)
    return sampled_features, np.asarray(sampled_labels), None


def summarize_strategy_results(fold_results: pd.DataFrame) -> pd.DataFrame:
    """Return each strategy's mean and sample SD across the shared CV folds."""
    required = {"strategy", "fit_seconds", *METRICS}
    if fold_results.empty or not required.issubset(fold_results.columns):
        raise ValueError("Fold results are empty or missing required comparison columns.")

    summaries: list[dict[str, Any]] = []
    for strategy, rows in fold_results.groupby("strategy", sort=False):
        summary: dict[str, Any] = {"strategy": strategy, "fold_count": int(len(rows))}
        for metric in METRICS:
            values = rows[metric].to_numpy(dtype=np.float64)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {metric} values found for {strategy}.")
            summary[f"{metric}_mean"] = float(np.mean(values))
            summary[f"{metric}_std"] = float(np.std(values, ddof=1))
        fit_seconds = rows["fit_seconds"].to_numpy(dtype=np.float64)
        if not np.isfinite(fit_seconds).all() or (fit_seconds < 0).any():
            raise ValueError(f"Invalid fit duration values found for {strategy}.")
        summary["fit_seconds_mean"] = float(np.mean(fit_seconds))
        summaries.append(summary)

    return pd.DataFrame(summaries).sort_values(
        "pr_auc_mean",
        ascending=False,
        ignore_index=True,
    )


def run_imbalance_comparison(project_root: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Compare four strategies on the saved training partition with shared folds."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    benchmark_metadata_path = (
        project_root / "reports" / "model_selection" / "v1" / "repeated_cv_metadata.json"
    )
    for path in (data_path, indices_path, split_metadata_path, benchmark_metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required imbalance-comparison input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    benchmark_metadata = json.loads(benchmark_metadata_path.read_text(encoding="utf-8"))
    source_hash = sha256_file(data_path)
    split_hash = sha256_file(indices_path)
    if source_hash != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the saved train/holdout split.")
    if split_hash != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved train/holdout indices do not match split metadata.")
    if benchmark_metadata["source_sha256"] != source_hash:
        raise ValueError("CL-020 benchmark was generated from a different training file.")
    if benchmark_metadata["split_indices_sha256"] != split_hash:
        raise ValueError("CL-020 benchmark used different train/holdout indices.")
    if benchmark_metadata["cv_splits"] != CV_SPLITS or benchmark_metadata["cv_repeats"] != CV_REPEATS:
        raise ValueError("CL-020 CV settings differ from the imbalance comparison protocol.")
    if benchmark_metadata["random_seed"] != DEFAULT_RANDOM_SEED:
        raise ValueError("CL-020 random seed differs from the imbalance comparison protocol.")
    if benchmark_metadata["holdout_used_for_evaluation"]:
        raise ValueError("CL-020 metadata indicates the holdout was used during CV.")

    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")
    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
    training_frame = frame.iloc[train_indices]
    X_train, y_train = prepare_features_target(training_frame)

    xgboost_pipeline = build_benchmark_models()["xgboost"]
    base_classifier = xgboost_pipeline.named_steps["classifier"]
    base_parameters = base_classifier.get_params(deep=False)
    recorded_parameters = {
        name: base_parameters[name]
        for name in (
            "n_estimators",
            "learning_rate",
            "max_depth",
            "subsample",
            "colsample_bytree",
            "eval_metric",
            "tree_method",
            "n_jobs",
            "random_state",
        )
    }

    cross_validator = RepeatedStratifiedKFold(
        n_splits=CV_SPLITS,
        n_repeats=CV_REPEATS,
        random_state=DEFAULT_RANDOM_SEED,
    )
    fold_results: list[dict[str, Any]] = []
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
        repeat = (fold_index - 1) // CV_SPLITS + 1
        fold = (fold_index - 1) % CV_SPLITS + 1

        for strategy in STRATEGIES:
            sampling_start = time.perf_counter()
            strategy_features, strategy_labels, scale_pos_weight = (
                prepare_strategy_training_data(
                    X_fit_transformed,
                    y_fit,
                    strategy,
                )
            )
            sampling_seconds = time.perf_counter() - sampling_start
            classifier = clone(base_classifier)
            if scale_pos_weight is not None:
                classifier.set_params(scale_pos_weight=scale_pos_weight)

            fit_start = time.perf_counter()
            classifier.fit(strategy_features, strategy_labels)
            fit_seconds = time.perf_counter() - fit_start
            probabilities = classifier.predict_proba(X_validation_transformed)[:, 1]
            metrics = evaluate_probabilities(y_validation, probabilities)
            class_counts = np.bincount(strategy_labels.astype(np.int8), minlength=2)
            fold_results.append(
                {
                    "strategy": strategy,
                    "repeat": repeat,
                    "fold": fold,
                    "train_rows_before_sampling": int(len(y_fit)),
                    "train_positive_rate_before_sampling": float(np.mean(y_fit)),
                    "train_rows_after_sampling": int(len(strategy_labels)),
                    "train_negative_count_after_sampling": int(class_counts[0]),
                    "train_positive_count_after_sampling": int(class_counts[1]),
                    "scale_pos_weight": scale_pos_weight,
                    "preprocessing_seconds": preprocessing_seconds,
                    "sampling_seconds": sampling_seconds,
                    "fit_seconds": fit_seconds,
                    "roc_auc": metrics["roc_auc"],
                    "pr_auc": metrics["pr_auc_average_precision"],
                    "ks": metrics["ks_statistic"],
                    "brier": metrics["brier_score"],
                    "accuracy": metrics["accuracy"],
                }
            )
            print(
                f"repeat {repeat}, fold {fold}, {strategy}: "
                f"PR-AUC={metrics['pr_auc_average_precision']:.5f}",
                flush=True,
            )

    fold_frame = pd.DataFrame(fold_results)
    summary_frame = summarize_strategy_results(fold_frame)
    output_dir = project_root / "reports" / "imbalance_handling" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    folds_path = output_dir / "imbalance_handling_folds.csv"
    summary_path = output_dir / "imbalance_handling_summary.csv"
    metadata_path = output_dir / "imbalance_handling_metadata.json"
    fold_frame.to_csv(folds_path, index=False)
    summary_frame.to_csv(summary_path, index=False)

    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": source_hash,
        "split_indices_sha256": split_hash,
        "training_rows": int(len(train_indices)),
        "holdout_rows": int(split_metadata["test_row_count"]),
        "holdout_used": False,
        "application_test_used": False,
        "cv_strategy": "RepeatedStratifiedKFold",
        "cv_splits": CV_SPLITS,
        "cv_repeats": CV_REPEATS,
        "random_seed": DEFAULT_RANDOM_SEED,
        "model": "XGBoost",
        "model_parameters": recorded_parameters,
        "strategies": {
            "none": "No class weighting or resampling.",
            "class_weight": (
                "XGBoost scale_pos_weight = negative/positive count in each training fold."
            ),
            "smote": "Default SMOTE, applied to each preprocessed training fold only.",
            "undersampling": (
                "RandomUnderSampler, applied to each preprocessed training fold only."
            ),
        },
        "validation_distribution": "Original, naturally imbalanced fold labels.",
        "metrics": list(METRICS),
        "aggregation": "mean and sample standard deviation across the six CV folds",
        "leakage_safe": True,
        "fold_results_file": folds_path.name,
        "summary_file": summary_path.name,
        "scikit_learn_version": sklearn.__version__,
        "xgboost_version": xgboost.__version__,
        "imbalanced_learn_version": imblearn.__version__,
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return fold_frame, summary_frame, metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    _, summary, metadata = run_imbalance_comparison(project_root)
    print("\nLeakage-safe XGBoost imbalance comparison (mean and SD):")
    print(summary.to_string(index=False))
    print(
        f"\nSaved {metadata['cv_splits'] * metadata['cv_repeats']} folds per strategy under "
        f"{project_root / 'reports' / 'imbalance_handling' / 'v1'}"
    )


if __name__ == "__main__":
    main()
