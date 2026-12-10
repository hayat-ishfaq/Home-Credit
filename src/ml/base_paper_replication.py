"""Legacy SMOTE-before-split exercise; not a full base-paper reproduction."""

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
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

from .model_selection import build_searches, load_selected_parameters
from .preprocessing import build_preprocessor, prepare_features_target
from .splits import DEFAULT_RANDOM_SEED, sha256_file

BASELINE_MODEL_NAMES = ("logistic_regression", "xgboost")


def build_replication_models(
    project_root: Path,
) -> tuple[dict[str, BaseEstimator], dict[str, dict[str, Any]]]:
    """Reuse the leakage-safe model-selection configurations for replication."""
    selection_dir = project_root / "reports" / "model_selection" / "v1"
    cv_results_path = selection_dir / "training_cv_results.csv"
    if not cv_results_path.is_file():
        raise FileNotFoundError(f"Training-only model selections not found: {cv_results_path}")

    searches = build_searches()
    models: dict[str, BaseEstimator] = {}
    selected_configurations: dict[str, dict[str, Any]] = {}
    for model_name in BASELINE_MODEL_NAMES:
        pipeline, _ = searches[model_name]
        selected = load_selected_parameters(model_name, cv_results_path)
        classifier_parameters = {
            key.split("__", 1)[1]: value
            for key, value in selected.items()
        }
        classifier = clone(pipeline.named_steps["classifier"]).set_params(
            **classifier_parameters
        )
        models[model_name] = classifier
        selected_configurations[model_name] = selected
    return models, selected_configurations


def run_smote_before_split(
    features: Any,
    target: pd.Series | np.ndarray,
    classifiers: dict[str, BaseEstimator],
    *,
    random_seed: int = DEFAULT_RANDOM_SEED,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Apply SMOTE to all rows, then split and evaluate the requested models."""
    labels = np.asarray(target)
    if labels.ndim != 1 or features.shape[0] != labels.size:
        raise ValueError("Features and target must contain the same number of rows.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Target must contain only the binary labels 0 and 1.")
    if not classifiers:
        raise ValueError("At least one classifier is required.")

    original_counts = pd.Series(labels).value_counts().sort_index()
    balanced_features, balanced_labels = SMOTE(random_state=random_seed).fit_resample(
        features,
        labels,
    )
    train_features, test_features, train_labels, test_labels = train_test_split(
        balanced_features,
        balanced_labels,
        test_size=0.2,
        random_state=random_seed,
        stratify=balanced_labels,
    )

    results: dict[str, dict[str, Any]] = {}
    for model_name, classifier in classifiers.items():
        fitted_classifier = clone(classifier)
        fitted_classifier.fit(train_features, train_labels)
        predictions = fitted_classifier.predict(test_features)
        results[model_name] = {
            "accuracy": float(accuracy_score(test_labels, predictions)),
            "confusion_matrix": confusion_matrix(
                test_labels,
                predictions,
                labels=[0, 1],
            ).astype(int).tolist(),
        }

    context = {
        "original_row_count": int(labels.size),
        "original_class_counts": {
            str(label): int(count) for label, count in original_counts.items()
        },
        "smote_row_count": int(len(balanced_labels)),
        "smote_class_counts": {
            str(label): int(count)
            for label, count in pd.Series(balanced_labels).value_counts().sort_index().items()
        },
        "train_row_count": int(len(train_labels)),
        "test_row_count": int(len(test_labels)),
        "test_positive_rate": float(np.mean(test_labels == 1)),
    }
    return results, context


def run_replication(project_root: Path) -> dict[str, Any]:
    """Run the legacy leakage-prone protocol without touching app_test."""
    data_path = project_root / "data" / "application_train.csv"
    selection_dir = project_root / "reports" / "model_selection" / "v1"
    cv_metadata_path = selection_dir / "training_cv_metadata.json"
    holdout_metrics_path = selection_dir / "holdout_metrics.json"
    split_metadata_path = project_root / "reports" / "splits" / "v1" / "split_metadata.json"
    for path in (data_path, cv_metadata_path, holdout_metrics_path, split_metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required replication input not found: {path}")

    source_hash = sha256_file(data_path)
    cv_metadata = json.loads(cv_metadata_path.read_text(encoding="utf-8"))
    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    holdout_metrics = json.loads(holdout_metrics_path.read_text(encoding="utf-8"))
    if cv_metadata["source_sha256"] != source_hash or split_metadata["source_sha256"] != source_hash:
        raise ValueError("Saved model results or split do not match application_train.csv.")
    if holdout_metrics["source_sha256"] != source_hash:
        raise ValueError("Leakage-safe holdout metrics do not match application_train.csv.")
    if cv_metadata["holdout_used_for_model_selection"]:
        raise ValueError("Saved model selections indicate the holdout influenced selection.")
    if not holdout_metrics["holdout_used_only_for_final_evaluation"]:
        raise ValueError("Saved reference metrics are not a leakage-safe final holdout result.")
    if int(holdout_metrics["holdout_row_count"]) != int(split_metadata["test_row_count"]):
        raise ValueError("Leakage-safe holdout row count does not match the saved split.")

    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")
    features, target = prepare_features_target(frame)

    # This full-table fit and resampling intentionally reproduce the ticket's
    # leakage-prone ordering; it must not be used for production model selection.
    preprocessor = build_preprocessor()
    transformed_features = preprocessor.fit_transform(features, target)
    if sparse.issparse(transformed_features):
        transformed_features = transformed_features.tocsr().astype(np.float32)
    else:
        transformed_features = np.asarray(transformed_features, dtype=np.float32)

    classifiers, selected_configurations = build_replication_models(project_root)
    replication_results, sample_context = run_smote_before_split(
        transformed_features,
        target,
        classifiers,
    )
    safe_models = {
        model["model"]: model
        for model in holdout_metrics["models"]
        if model["model"] in BASELINE_MODEL_NAMES
    }
    comparison_rows: list[dict[str, Any]] = []
    model_results: list[dict[str, Any]] = []
    for model_name in BASELINE_MODEL_NAMES:
        if model_name not in safe_models:
            raise ValueError(f"Leakage-safe holdout metrics missing {model_name}.")
        replication = replication_results[model_name]
        safe_accuracy = float(safe_models[model_name]["metrics"]["accuracy"])
        difference = replication["accuracy"] - safe_accuracy
        row = {
            "model": model_name,
            "selected_parameters": selected_configurations[model_name],
            "smote_before_split_accuracy": replication["accuracy"],
            "leakage_safe_holdout_accuracy": safe_accuracy,
            "accuracy_difference": difference,
            "accuracy_difference_percentage_points": difference * 100,
            "smote_test_rows": sample_context["test_row_count"],
            "smote_test_positive_rate": sample_context["test_positive_rate"],
            "leakage_safe_test_rows": int(holdout_metrics["holdout_row_count"]),
            "leakage_safe_test_positive_rate": float(
                holdout_metrics["holdout_target_counts"]["1"]
                / holdout_metrics["holdout_row_count"]
            ),
            "confusion_matrix": replication["confusion_matrix"],
        }
        model_results.append(row)
        comparison_rows.append(
            {
                **row,
                "selected_parameters": json.dumps(
                    selected_configurations[model_name],
                    sort_keys=True,
                ),
                "confusion_matrix": json.dumps(replication["confusion_matrix"]),
            }
        )

    output_dir = selection_dir
    results_path = output_dir / "base_paper_replication.csv"
    metadata_path = output_dir / "base_paper_replication_metadata.json"
    pd.DataFrame(comparison_rows).to_csv(results_path, index=False)
    result: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": source_hash,
        "application_test_used": False,
        "protocol": (
            "Fit preprocessing on the full labeled application_train table, "
            "apply SMOTE to all rows, then create a stratified 80/20 split."
        ),
        "intentionally_leakage_prone": True,
        "metric": "accuracy",
        "random_seed": DEFAULT_RANDOM_SEED,
        "holdout_used_only_for_final_reference": True,
        "smote": {
            "strategy": "auto",
            "random_state": DEFAULT_RANDOM_SEED,
            **sample_context,
        },
        "leakage_safe_reference": {
            "results_file": holdout_metrics_path.name,
            "holdout_row_count": int(holdout_metrics["holdout_row_count"]),
            "holdout_positive_rate": float(
                holdout_metrics["holdout_target_counts"]["1"]
                / holdout_metrics["holdout_row_count"]
            ),
        },
        "models": model_results,
        "scikit_learn_version": sklearn.__version__,
        "xgboost_version": xgboost.__version__,
        "imbalanced_learn_version": imblearn.__version__,
        "results_file": results_path.name,
    }
    metadata_path.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return result


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    result = run_replication(project_root)
    print(
        "Legacy SMOTE-before-split exercise "
        "(intentionally leakage-prone; not a full paper replication):"
    )
    for model in result["models"]:
        print(
            f"{model['model']}: accuracy={model['smote_before_split_accuracy']:.5f}, "
            f"leakage-safe accuracy={model['leakage_safe_holdout_accuracy']:.5f}, "
            f"difference={model['accuracy_difference_percentage_points']:+.3f} pp"
        )
    print(
        f"Balanced rows: {result['smote']['smote_row_count']:,}; "
        f"test rows: {result['smote']['test_row_count']:,}; "
        "application_test.csv used: False"
    )


if __name__ == "__main__":
    main()
