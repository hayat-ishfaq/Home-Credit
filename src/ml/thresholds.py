"""Cost-based threshold analysis for saved default-risk models."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from .preprocessing import EXTERNAL_SCORE_COLUMNS, exclude_external_scores, prepare_features_target
from .splits import sha256_file


def threshold_metrics(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
    threshold: float,
    false_positive_cost: float = 1.0,
    false_negative_cost: float = 5.0,
) -> dict[str, Any]:
    """Calculate aggregate cost and classification metrics at one threshold."""
    labels = np.asarray(y_true)
    scores = np.asarray(probabilities, dtype=np.float64)
    if labels.ndim != 1 or scores.ndim != 1 or labels.shape != scores.shape:
        raise ValueError("Labels and probabilities must be matching one-dimensional arrays.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Labels must contain only 0 and 1.")
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Probabilities must be finite values between 0 and 1.")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("Threshold must be between 0 and 1.")
    if false_positive_cost < 0 or false_negative_cost < 0:
        raise ValueError("Costs must be non-negative.")

    predictions = (scores >= threshold).astype(np.int8)
    matrix = confusion_matrix(labels, predictions, labels=[0, 1])
    tn, fp = int(matrix[0, 0]), int(matrix[0, 1])
    fn, tp = int(matrix[1, 0]), int(matrix[1, 1])
    total_cost = fp * false_positive_cost + fn * false_negative_cost

    return {
        "threshold": float(threshold),
        "expected_cost_per_applicant": float(total_cost / len(labels)),
        "total_cost": float(total_cost),
        "false_positive_cost": float(false_positive_cost),
        "false_negative_cost": float(false_negative_cost),
        "precision": float(precision_score(labels, predictions, zero_division=0)),
        "recall": float(recall_score(labels, predictions, zero_division=0)),
        "f1": float(f1_score(labels, predictions, zero_division=0)),
        "confusion_matrix_labels": [0, 1],
        "confusion_matrix": matrix.astype(int).tolist(),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
    }


def optimal_cost_threshold(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
    false_positive_cost: float = 1.0,
    false_negative_cost: float = 5.0,
) -> dict[str, Any]:
    """Find the minimum-cost threshold over observed probability cut points."""
    labels = np.asarray(y_true)
    scores = np.asarray(probabilities, dtype=np.float64)
    if labels.shape != scores.shape:
        raise ValueError("Labels and probabilities must have the same shape.")

    candidates = np.unique(np.concatenate(([0.0, 1.0], scores)))
    rows = [
        threshold_metrics(
            labels,
            scores,
            float(candidate),
            false_positive_cost,
            false_negative_cost,
        )
        for candidate in candidates
    ]
    minimum = min(row["expected_cost_per_applicant"] for row in rows)
    tied = [row for row in rows if np.isclose(row["expected_cost_per_applicant"], minimum, rtol=1e-12, atol=1e-12)]
    selected = max(tied, key=lambda row: row["threshold"])
    return selected


def run_threshold_analysis(project_root: Path, false_positive_cost: float = 1.0, false_negative_cost: float = 5.0) -> dict[str, Any]:
    """Evaluate calibrated standard and thin-file models on the untouched holdout."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    model_dir = project_root / "models" / "v1"
    metadata_path = model_dir / "metadata.json"
    manifest_path = model_dir / "checksums.sha256"
    required = (
        data_path,
        indices_path,
        split_metadata_path,
        metadata_path,
        manifest_path,
        model_dir / "standard.pkl",
        model_dir / "thin_file.pkl",
    )
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f"Required threshold input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the saved split.")
    if sha256_file(indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")

    with np.load(indices_path) as saved_indices:
        test_indices = saved_indices["test_indices"]
    frame = pd.read_csv(data_path).iloc[test_indices]
    X_holdout, y_holdout = prepare_features_target(frame)
    thin_X_holdout = exclude_external_scores(X_holdout)

    variants: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    for variant, filename in (("standard", "standard.pkl"), ("thin_file", "thin_file.pkl")):
        calibration = metadata["variants"][variant].get("calibration")
        if calibration is None:
            raise ValueError(f"{variant} model must be calibrated before threshold analysis.")
        model = joblib.load(model_dir / filename)
        X_variant = X_holdout if variant == "standard" else thin_X_holdout
        probabilities = model.predict_proba(X_variant)[:, 1]
        default_threshold = threshold_metrics(y_holdout, probabilities, 0.5, false_positive_cost, false_negative_cost)
        optimal = optimal_cost_threshold(y_holdout, probabilities, false_positive_cost, false_negative_cost)
        variants[variant] = {
            "default_threshold": default_threshold,
            "minimum_cost_threshold": optimal,
        }
        for point_name, point in (("default_0.5", default_threshold), ("minimum_cost", optimal)):
            rows.append({"variant": variant, "point": point_name, **point})

    output_dir = project_root / "reports" / "thresholds" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    document = {
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "holdout_rows": int(len(y_holdout)),
        "holdout_used_only_for_final_evaluation": True,
        "false_positive_cost": float(false_positive_cost),
        "false_negative_cost": float(false_negative_cost),
        "cost_definition": "FP * false_positive_cost + FN * false_negative_cost",
        "variants": variants,
    }
    (output_dir / "cost_threshold_metrics.json").write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    pd.DataFrame(rows).to_csv(output_dir / "cost_threshold_metrics.csv", index=False)
    print(f"Saved cost-threshold results under {output_dir}")
    return document


def main() -> None:
    run_threshold_analysis(Path(__file__).resolve().parents[2])


if __name__ == "__main__":
    main()
