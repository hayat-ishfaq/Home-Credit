"""Best-effort, leakage-safe reconstruction of the disclosed paper protocol."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import imblearn
import numpy as np
import pandas as pd
import sklearn
import xgboost
from imblearn.over_sampling import SMOTE
from scipy import sparse
from sklearn.base import BaseEstimator, clone
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from .model_selection import build_searches
from .preprocessing import build_preprocessor, prepare_features_target
from .splits import DEFAULT_RANDOM_SEED, sha256_file

PAPER_REPORTED_XGBOOST_DEPTH = 4
PAPER_RECONSTRUCTION_MODELS = ("logistic_regression", "xgboost")


def _class_counts(labels: np.ndarray) -> dict[str, int]:
    counts = pd.Series(labels).value_counts().sort_index()
    return {str(label): int(count) for label, count in counts.items()}


def run_training_only_smote(
    features: pd.DataFrame,
    target: pd.Series | np.ndarray,
    train_indices: np.ndarray,
    test_indices: np.ndarray,
    classifiers: dict[str, BaseEstimator],
    preprocessor: BaseEstimator,
    *,
    random_seed: int = DEFAULT_RANDOM_SEED,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Fit preprocessing and SMOTE on training rows; evaluate on untouched rows."""
    labels = np.asarray(target)
    train_indices = np.asarray(train_indices, dtype=np.int64)
    test_indices = np.asarray(test_indices, dtype=np.int64)
    if not isinstance(features, pd.DataFrame):
        raise TypeError("Features must be a pandas DataFrame.")
    if labels.ndim != 1 or len(features) != labels.size:
        raise ValueError("Features and target must contain the same number of rows.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Target must contain only the binary labels 0 and 1.")
    if not classifiers:
        raise ValueError("At least one classifier is required.")

    combined_indices = np.concatenate((train_indices, test_indices))
    expected_indices = np.arange(labels.size, dtype=np.int64)
    if (
        combined_indices.size != labels.size
        or not np.array_equal(np.sort(combined_indices), expected_indices)
        or np.intersect1d(train_indices, test_indices).size
    ):
        raise ValueError("Train and test indices must partition every row exactly once.")
    if len(np.unique(labels[train_indices])) != 2 or len(np.unique(labels[test_indices])) != 2:
        raise ValueError("Both partitions must contain both target classes.")

    train_features = features.iloc[train_indices]
    test_features = features.iloc[test_indices]
    train_labels = labels[train_indices]
    test_labels = labels[test_indices]

    train_matrix = preprocessor.fit_transform(train_features, train_labels)
    test_matrix = preprocessor.transform(test_features)
    if sparse.issparse(train_matrix):
        train_matrix = train_matrix.tocsr().astype(np.float32)
        test_matrix = test_matrix.tocsr().astype(np.float32)
    else:
        train_matrix = np.asarray(train_matrix, dtype=np.float32)
        test_matrix = np.asarray(test_matrix, dtype=np.float32)

    resampled_features, resampled_labels = SMOTE(random_state=random_seed).fit_resample(
        train_matrix,
        train_labels,
    )
    results: dict[str, dict[str, Any]] = {}
    for model_name, classifier in classifiers.items():
        fitted_classifier = clone(classifier)
        fitted_classifier.fit(resampled_features, resampled_labels)
        probabilities = fitted_classifier.predict_proba(test_matrix)[:, 1]
        predictions = (probabilities >= 0.5).astype(np.int8)
        results[model_name] = {
            "accuracy": float(accuracy_score(test_labels, predictions)),
            "precision": float(
                precision_score(test_labels, predictions, zero_division=0)
            ),
            "recall": float(recall_score(test_labels, predictions, zero_division=0)),
            "f1": float(f1_score(test_labels, predictions, zero_division=0)),
            "roc_auc": float(roc_auc_score(test_labels, probabilities)),
            "pr_auc_average_precision": float(
                average_precision_score(test_labels, probabilities)
            ),
            "brier_score": float(brier_score_loss(test_labels, probabilities)),
            "confusion_matrix": confusion_matrix(
                test_labels,
                predictions,
                labels=[0, 1],
            ).astype(int).tolist(),
            "test_rows": int(len(test_labels)),
            "test_positive_rate": float(np.mean(test_labels == 1)),
        }

    majority_class = int(np.bincount(train_labels).argmax())
    context = {
        "row_count": int(labels.size),
        "train_row_count": int(len(train_labels)),
        "test_row_count": int(len(test_labels)),
        "train_class_counts_before_smote": _class_counts(train_labels),
        "train_class_counts_after_smote": _class_counts(resampled_labels),
        "test_class_counts": _class_counts(test_labels),
        "test_positive_rate": float(np.mean(test_labels == 1)),
        "smote_applied_to": "training partition only, after training-only preprocessing",
        "preprocessor_fit_rows": int(len(train_labels)),
        "transformed_feature_count": int(train_matrix.shape[1]),
        "majority_class_baseline": {
            "class": majority_class,
            "test_accuracy": float(
                accuracy_score(
                    test_labels,
                    np.full(test_labels.shape, majority_class, dtype=np.int8),
                )
            ),
        },
    }
    return results, context


def run_best_effort_reconstruction(project_root: Path) -> dict[str, Any]:
    """Evaluate the reported paper components with explicit project assumptions."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    required_paths = (data_path, indices_path, split_metadata_path)
    for path in required_paths:
        if not path.is_file():
            raise FileNotFoundError(f"Required reconstruction input not found: {path}")

    source_hash = sha256_file(data_path)
    indices_hash = sha256_file(indices_path)
    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    if split_metadata["source_sha256"] != source_hash:
        raise ValueError("Training data does not match the saved split source.")
    if split_metadata["split_indices_sha256"] != indices_hash:
        raise ValueError("Saved split indices do not match split metadata.")
    if (
        int(split_metadata["random_seed"]) != DEFAULT_RANDOM_SEED
        or float(split_metadata["test_size"]) != 0.2
        or split_metadata["stratified_on"] != "TARGET"
    ):
        raise ValueError("Saved split does not match the declared stratified 80/20 seed-42 split.")

    frame = pd.read_csv(data_path)
    if len(frame) != int(split_metadata["row_count"]):
        raise ValueError("Training data row count does not match split metadata.")
    features, target = prepare_features_target(frame)
    if "TARGET" in features.columns:
        raise ValueError("Target column leaked into reconstruction features.")

    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
        test_indices = saved_indices["test_indices"]

    searches = build_searches()
    logistic_regression = clone(
        searches["logistic_regression"][0].named_steps["classifier"]
    ).set_params(C=1.0)
    xgboost_model = clone(
        searches["xgboost"][0].named_steps["classifier"]
    ).set_params(max_depth=PAPER_REPORTED_XGBOOST_DEPTH)
    classifiers = {
        "logistic_regression": logistic_regression,
        "xgboost": xgboost_model,
    }

    results, context = run_training_only_smote(
        features,
        target,
        train_indices,
        test_indices,
        classifiers,
        build_preprocessor(),
    )
    output_dir = project_root / "reports" / "model_selection" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "best_effort_paper_reconstruction.csv"
    metadata_path = output_dir / "best_effort_paper_reconstruction_metadata.json"

    parameter_assumptions = {
        "logistic_regression": {
            "solver": "liblinear",
            "C": 1.0,
            "max_iter": 1000,
            "random_state": DEFAULT_RANDOM_SEED,
            "assumption": "C and solver are not reported by the paper; fixed to the project's declared baseline, without tuning.",
        },
        "xgboost": {
            "max_depth": PAPER_REPORTED_XGBOOST_DEPTH,
            "n_estimators": 250,
            "learning_rate": 0.05,
            "subsample": 0.9,
            "colsample_bytree": 0.9,
            "eval_metric": "logloss",
            "tree_method": "hist",
            "random_state": DEFAULT_RANDOM_SEED,
            "assumption": "Depth four is reported in the paper prose; all remaining parameters are the project's fixed baseline because the paper does not report them.",
        },
    }
    rows = [
        {"model": model_name, **metrics}
        for model_name, metrics in results.items()
    ]
    pd.DataFrame(rows).to_csv(results_path, index=False)
    report: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": source_hash,
        "split_indices_sha256": indices_hash,
        "exact_paper_replication": False,
        "paper_reference": "Yang et al. (2025), arXiv:2505.20815, Sections II-III",
        "protocol": (
            "Best-effort reconstruction of disclosed components: application_train only, "
            "saved stratified 80/20 seed-42 split, training-only preprocessing, and SMOTE "
            "on training data only; evaluate on the untouched natural-prevalence holdout."
        ),
        "preprocessing": (
            "Drop TARGET and SK_ID_CURR; fit median/mode imputation, numeric standardization, "
            "and one-hot encoding on training rows only. Exact paper feature-selection/PCA "
            "procedures are not disclosed and are not recreated."
        ),
        "paper_reported": {
            "smote": True,
            "xgboost_best_max_depth": PAPER_REPORTED_XGBOOST_DEPTH,
            "split_seed_cv_and_other_hyperparameters": "not specified in accessible methods",
        },
        "deviations_and_assumptions": [
            "Supplementary Home Credit tables are unavailable; only application_train.csv is used.",
            "The paper does not disclose the split, seed, CV fold count, or most hyperparameters.",
            "Preprocessing and SMOTE are fit/applied on training rows only to avoid leakage; the paper does not specify their split placement.",
            "The paper's exact correlation, information-gain, and PCA feature-engineering procedure is not specified; the project pipeline is used instead.",
            "Only logistic regression and XGBoost are evaluated here, not all eleven paper algorithms.",
            "The project holds the reported XGBoost depth at four and does not tune to match paper metrics; remaining fixed values are disclosed assumptions.",
            "Metrics use the natural-prevalence project holdout at threshold 0.5; the paper's test prevalence and threshold are not reported.",
        ],
        "context": context,
        "model_parameter_assumptions": parameter_assumptions,
        "models": rows,
        "metric_threshold": 0.5,
        "scikit_learn_version": sklearn.__version__,
        "xgboost_version": xgboost.__version__,
        "imbalanced_learn_version": imblearn.__version__,
        "results_file": results_path.name,
    }
    metadata_path.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    report = run_best_effort_reconstruction(project_root)
    print("Best-effort base-paper reconstruction (not an exact replication):")
    for model in report["models"]:
        print(
            f"{model['model']}: accuracy={model['accuracy']:.5f}, "
            f"precision={model['precision']:.5f}, recall={model['recall']:.5f}, "
            f"ROC-AUC={model['roc_auc']:.5f}, "
            f"average_precision={model['pr_auc_average_precision']:.5f}"
        )
    print(
        f"Training SMOTE class counts: "
        f"{report['context']['train_class_counts_after_smote']}; "
        f"untouched test positive rate: {report['context']['test_positive_rate']:.2%}"
    )
    print(f"Saved evidence: {report['results_file']}")


if __name__ == "__main__":
    main()
