"""Final holdout evaluation for the selected two-model lab comparison."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from .model_selection import build_searches, load_selected_parameters
from .preprocessing import prepare_features_target
from .splits import sha256_file


def evaluate_probabilities(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
) -> dict[str, Any]:
    """Calculate the required binary metrics at the declared 0.5 threshold."""
    labels = np.asarray(y_true)
    scores = np.asarray(probabilities, dtype=np.float64)
    if labels.ndim != 1 or scores.ndim != 1 or labels.shape != scores.shape:
        raise ValueError("Labels and predicted probabilities must be matching one-dimensional arrays.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Evaluation labels must contain only 0 and 1.")
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Predicted probabilities must be finite values between 0 and 1.")

    predictions = (scores >= 0.5).astype(np.int8)
    matrix = confusion_matrix(labels, predictions, labels=[0, 1])
    false_positive_rate, true_positive_rate, _ = roc_curve(labels, scores)
    return {
        "threshold": 0.5,
        "accuracy": float(accuracy_score(labels, predictions)),
        "precision": float(precision_score(labels, predictions, zero_division=0)),
        "recall": float(recall_score(labels, predictions, zero_division=0)),
        "f1": float(f1_score(labels, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "pr_auc_average_precision": float(average_precision_score(labels, scores)),
        "brier_score": float(brier_score_loss(labels, scores)),
        "ks_statistic": float(np.max(true_positive_rate - false_positive_rate)),
        "confusion_matrix_labels": [0, 1],
        "confusion_matrix": matrix.astype(int).tolist(),
    }


def run_final_evaluation(project_root: Path) -> dict[str, Any]:
    """Fit selected pipelines on train indices and score the holdout once."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    cv_dir = project_root / "reports" / "model_selection" / "v1"
    cv_results_path = cv_dir / "training_cv_results.csv"
    cv_metadata_path = cv_dir / "training_cv_metadata.json"
    for path in (data_path, indices_path, split_metadata_path, cv_results_path, cv_metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required modeling input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    cv_metadata = json.loads(cv_metadata_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the saved split.")
    if sha256_file(indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")
    if cv_metadata["holdout_used_for_model_selection"]:
        raise ValueError("The saved CV record indicates the holdout influenced model selection.")
    if cv_metadata["source_sha256"] != split_metadata["source_sha256"]:
        raise ValueError("CV results were generated from a different source dataset.")

    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
        test_indices = saved_indices["test_indices"]
    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")

    train_frame = frame.iloc[train_indices]
    holdout_frame = frame.iloc[test_indices]
    X_train, y_train = prepare_features_target(train_frame)
    X_holdout, y_holdout = prepare_features_target(holdout_frame)

    searches = build_searches()
    model_results: list[dict[str, Any]] = []
    for model_name in ("logistic_regression", "xgboost"):
        pipeline, _ = searches[model_name]
        parameters = load_selected_parameters(model_name, cv_results_path)
        final_pipeline = clone(pipeline).set_params(**parameters)
        fit_start = time.perf_counter()
        final_pipeline.fit(X_train, y_train)
        fit_seconds = time.perf_counter() - fit_start

        probability_start = time.perf_counter()
        probabilities = final_pipeline.predict_proba(X_holdout)[:, 1]
        prediction_seconds = time.perf_counter() - probability_start
        metrics = evaluate_probabilities(y_holdout, probabilities)
        model_results.append(
            {
                "model": model_name,
                "selected_parameters": parameters,
                "fit_seconds": fit_seconds,
                "prediction_seconds": prediction_seconds,
                "metrics": metrics,
            }
        )
        print(
            f"Evaluated {model_name} on the holdout: "
            f"ROC-AUC={metrics['roc_auc']:.5f}, "
            f"PR-AUC(AP)={metrics['pr_auc_average_precision']:.5f}.",
            flush=True,
        )

    result: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "split_random_seed": int(split_metadata["random_seed"]),
        "cv_random_seed": int(cv_metadata["random_seed"]),
        "holdout_row_count": int(len(y_holdout)),
        "holdout_target_counts": {
            str(key): int(value)
            for key, value in y_holdout.value_counts().sort_index().items()
        },
        "evaluation_threshold": 0.5,
        "holdout_used_only_for_final_evaluation": True,
        "scikit_learn_version": sklearn.__version__,
        "xgboost_version": xgboost.__version__,
        "models": model_results,
    }

    output_dir = project_root / "reports" / "model_selection" / "v1"
    json_path = output_dir / "holdout_metrics.json"
    csv_path = output_dir / "holdout_metrics.csv"
    json_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    flat_results = []
    for model in model_results:
        flat_results.append(
            {
                "model": model["model"],
                "selected_parameters": json.dumps(model["selected_parameters"], sort_keys=True),
                **{
                    key: value
                    for key, value in model["metrics"].items()
                    if key not in {"confusion_matrix", "confusion_matrix_labels"}
                },
                "confusion_matrix_labels": json.dumps(model["metrics"]["confusion_matrix_labels"]),
                "confusion_matrix": json.dumps(model["metrics"]["confusion_matrix"]),
            }
        )
    pd.DataFrame(flat_results).to_csv(csv_path, index=False)
    return result


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    results = run_final_evaluation(project_root)
    print("\nFinal 20% holdout results (threshold 0.5):")
    for model in results["models"]:
        print(
            f"{model['model']}: "
            f"accuracy={model['metrics']['accuracy']:.5f}, "
            f"precision={model['metrics']['precision']:.5f}, "
            f"recall={model['metrics']['recall']:.5f}, "
            f"F1={model['metrics']['f1']:.5f}, "
            f"ROC-AUC={model['metrics']['roc_auc']:.5f}, "
            f"PR-AUC(AP)={model['metrics']['pr_auc_average_precision']:.5f}, "
            f"Brier={model['metrics']['brier_score']:.5f}, "
            f"KS={model['metrics']['ks_statistic']:.5f}, "
            f"confusion_matrix={model['metrics']['confusion_matrix']}"
        )
    print(f"\nSaved aggregate metrics under {project_root / 'reports' / 'model_selection' / 'v1'}")


if __name__ == "__main__":
    main()
