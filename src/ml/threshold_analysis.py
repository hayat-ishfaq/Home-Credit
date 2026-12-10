"""Cost-based threshold analysis for calibrated XGBoost variants."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .calibration import VARIANT_FILES
from .model_artifacts import verify_checksum_manifest
from .preprocessing import EXTERNAL_SCORE_COLUMNS, exclude_external_scores, prepare_features_target
from .splits import sha256_file

COST_RATIOS = {
    "equal_cost": (1.0, 1.0),
    "fn_cost_5x": (1.0, 5.0),
    "fn_cost_10x": (1.0, 10.0),
}
THRESHOLDS = tuple(round(float(value), 2) for value in np.linspace(0.01, 0.99, 99))


def threshold_metrics(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
    threshold: float,
    false_positive_cost: float = 1.0,
    false_negative_cost: float = 5.0,
) -> dict[str, float | int | list[int]]:
    """Calculate aggregate metrics and expected unit cost at one threshold."""
    labels = np.asarray(y_true)
    scores = np.asarray(probabilities, dtype=np.float64)
    if labels.ndim != 1 or scores.ndim != 1 or labels.shape != scores.shape:
        raise ValueError("Labels and probabilities must be matching one-dimensional arrays.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Threshold labels must contain only 0 and 1.")
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Threshold probabilities must be finite values between 0 and 1.")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("Threshold must be between 0 and 1.")
    if false_positive_cost < 0 or false_negative_cost < 0:
        raise ValueError("Cost weights must be non-negative.")

    predictions = (scores >= threshold).astype(np.int8)
    tn, fp, fn, tp = confusion_matrix(labels, predictions, labels=[0, 1]).ravel()
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    total_cost = fp * false_positive_cost + fn * false_negative_cost
    return {
        "threshold": float(threshold),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
        "accuracy": float((tp + tn) / labels.size),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "false_positive_cost": float(false_positive_cost),
        "false_negative_cost": float(false_negative_cost),
        "total_cost": float(total_cost),
        "cost_per_applicant": float(total_cost / labels.size),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
    }


def optimal_threshold(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
    thresholds: tuple[float, ...] = THRESHOLDS,
    false_positive_cost: float = 1.0,
    false_negative_cost: float = 5.0,
) -> dict[str, float | int | list[int]]:
    """Return the lowest-threshold tie winner for minimum cost."""
    if not thresholds:
        raise ValueError("At least one threshold is required.")
    rows = [
        threshold_metrics(
            y_true,
            probabilities,
            threshold,
            false_positive_cost,
            false_negative_cost,
        )
        for threshold in thresholds
    ]
    minimum = min(float(row["cost_per_applicant"]) for row in rows)
    for row in rows:
        if float(row["cost_per_applicant"]) == minimum:
            return row
    raise AssertionError("Cost threshold search unexpectedly found no result.")


def _plot_cost_curves(
    rows: list[dict[str, Any]],
    output_path: Path,
) -> None:
    figure, axis = plt.subplots(figsize=(9, 6))
    colors = {"standard": "#1f77b4", "thin_file": "#ff7f0e"}
    linestyles = {"equal_cost": "-", "fn_cost_5x": "--", "fn_cost_10x": ":"}
    for variant in VARIANT_FILES:
        for cost_profile in COST_RATIOS:
            profile_rows = [
                row
                for row in rows
                if row["variant"] == variant and row["cost_profile"] == cost_profile
            ]
            profile_rows.sort(key=lambda row: row["threshold"])
            axis.plot(
                [row["threshold"] for row in profile_rows],
                [row["cost_per_applicant"] for row in profile_rows],
                color=colors[variant],
                linestyle=linestyles[cost_profile],
                linewidth=1.0,
            )

    axis.set(
        xlabel="Default probability threshold",
        ylabel="Illustrative cost per applicant",
        title="Holdout cost-based threshold sensitivity",
        xlim=(0.01, 0.99),
    )
    axis.grid(alpha=0.2)
    axis.legend(
        [
            plt.Line2D([0], [0], color=colors["standard"], linestyle="-"),
            plt.Line2D([0], [0], color=colors["thin_file"], linestyle="-"),
            plt.Line2D([0], [0], color="black", linestyle="-"),
            plt.Line2D([0], [0], color="black", linestyle="--"),
            plt.Line2D([0], [0], color="black", linestyle=":"),
        ],
        ["standard", "thin_file", "equal cost", "FN 5x", "FN 10x"],
        loc="best",
    )
    figure.tight_layout()
    figure.savefig(output_path, dpi=160)
    plt.close(figure)


def run_threshold_analysis(project_root: Path) -> dict[str, Any]:
    """Sweep calibrated variant thresholds on the untouched holdout."""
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
        *(model_dir / name for name in VARIANT_FILES.values()),
    )
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f"Required threshold-analysis input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the saved split.")
    if sha256_file(indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")
    if metadata.get("source_sha256") != split_metadata["source_sha256"]:
        raise ValueError("Model artifacts were built from different source data.")
    if metadata.get("split_indices_sha256") != split_metadata["split_indices_sha256"]:
        raise ValueError("Model artifacts were built using a different split.")

    with np.load(indices_path) as saved_indices:
        test_indices = saved_indices["test_indices"]
    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")
    X_holdout, y_holdout = prepare_features_target(frame.iloc[test_indices])
    thin_X_holdout = exclude_external_scores(X_holdout)

    variants = metadata.get("variants", {})
    sweep_rows: list[dict[str, Any]] = []
    optimal_rows: list[dict[str, Any]] = []
    plot_rows: list[dict[str, Any]] = []
    for variant, artifact_name in VARIANT_FILES.items():
        if variant not in variants:
            raise ValueError(f"Model metadata is missing variant: {variant}")
        artifact_path = model_dir / artifact_name
        verify_checksum_manifest(artifact_path, manifest_path)
        if variants[variant].get("sha256") != sha256_file(artifact_path):
            raise ValueError(f"{variant} metadata checksum does not match its artifact.")
        if not variants[variant].get("calibration"):
            raise ValueError(f"{variant} artifact is not calibrated.")

        model = joblib.load(artifact_path)
        variant_holdout = X_holdout if variant == "standard" else thin_X_holdout
        probabilities = model.predict_proba(variant_holdout)[:, 1]
        for profile_name, (fp_cost, fn_cost) in COST_RATIOS.items():
            best = optimal_threshold(
                y_holdout,
                probabilities,
                THRESHOLDS,
                fp_cost,
                fn_cost,
            )
            optimal_rows.append(
                {
                    "variant": variant,
                    "cost_profile": profile_name,
                    **best,
                }
            )
            for threshold in THRESHOLDS:
                row = threshold_metrics(
                    y_holdout,
                    probabilities,
                    threshold,
                    fp_cost,
                    fn_cost,
                )
                sweep_row = {
                    "variant": variant,
                    "cost_profile": profile_name,
                    **row,
                }
                sweep_rows.append(sweep_row)
                plot_rows.append(sweep_row)

    output_dir = project_root / "reports" / "threshold_analysis" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    result_document = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "random_seed": int(split_metadata["random_seed"]),
        "holdout_rows": int(len(test_indices)),
        "holdout_used_only_for_final_evaluation": True,
        "cost_assumption": "Illustrative unit costs; real applicant-review and default-loss costs must be confirmed.",
        "cost_profiles": COST_RATIOS,
        "threshold_grid": list(THRESHOLDS),
        "optimal_thresholds": optimal_rows,
    }
    (output_dir / "threshold_analysis.json").write_text(
        json.dumps(result_document, indent=2) + "\n",
        encoding="utf-8",
    )
    pd.DataFrame(sweep_rows).to_csv(output_dir / "threshold_sweep.csv", index=False)
    pd.DataFrame(optimal_rows).to_csv(output_dir / "optimal_thresholds.csv", index=False)
    _plot_cost_curves(plot_rows, output_dir / "cost_curves.png")

    print(f"Saved threshold-analysis results: {output_dir}")
    for row in optimal_rows:
        print(
            f"{row['variant']} / {row['cost_profile']}: "
            f"threshold={row['threshold']:.2f}, "
            f"cost/applicant={row['cost_per_applicant']:.5f}, "
            f"recall={row['recall']:.5f}.",
            flush=True,
        )
    return result_document


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    run_threshold_analysis(project_root)


if __name__ == "__main__":
    main()
