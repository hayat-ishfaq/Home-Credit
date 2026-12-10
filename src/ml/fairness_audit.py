"""Holdout fairness audit for gender and age, with and without sensitive inputs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .calibration import fit_calibrated_classifier
from .model_artifacts import verify_checksum_manifest
from .model_selection import build_searches, load_selected_parameters
from .preprocessing import prepare_features_target
from .splits import sha256_file

SENSITIVE_COLUMNS = ("CODE_GENDER", "DAYS_BIRTH")
AGE_BINS = (0, 25, 35, 45, 55, 65, 120)
AGE_LABELS = ("<25", "25-34", "35-44", "45-54", "55-64", "65+")
DEFAULT_THRESHOLD = 0.5
MINIMUM_GAP_GROUP_SIZE = 100
FAIRNESS_METRICS = ("approval_rate", "tpr", "fpr")


def build_sensitive_groups(frame: pd.DataFrame) -> dict[str, pd.Series]:
    """Create gender and EDA-consistent age bands for holdout group reporting."""
    missing_columns = set(SENSITIVE_COLUMNS) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"Sensitive audit columns are missing: {sorted(missing_columns)}")

    gender = frame["CODE_GENDER"].astype("string").fillna("(missing)").astype(str)
    age_years = -pd.to_numeric(frame["DAYS_BIRTH"], errors="raise") / 365.25
    age_band = pd.cut(
        age_years,
        bins=AGE_BINS,
        labels=AGE_LABELS,
        right=False,
        ordered=True,
    )
    age_band = age_band.astype("object").where(
        age_band.notna(),
        "(missing_or_out_of_range)",
    )
    return {
        "gender": gender.rename("group"),
        "age_band": pd.Series(age_band.astype(str), index=frame.index, name="group"),
    }


def exclude_sensitive_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Drop gender and mask age while retaining the cleaner's required schema."""
    missing_columns = set(SENSITIVE_COLUMNS) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"Sensitive model inputs are missing: {sorted(missing_columns)}")
    without_sensitive = frame.copy()
    without_sensitive["DAYS_BIRTH"] = np.nan
    return without_sensitive.drop(columns=["CODE_GENDER"])


def calculate_group_metrics(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
    groups: pd.Series,
    *,
    threshold: float = DEFAULT_THRESHOLD,
    model_variant: str,
    sensitive_attribute: str,
) -> pd.DataFrame:
    """Calculate approval, true-positive, and false-positive rates by group."""
    labels = np.asarray(y_true)
    scores = np.asarray(probabilities, dtype=np.float64)
    group_values = np.asarray(groups)
    if labels.ndim != 1 or scores.ndim != 1 or group_values.ndim != 1:
        raise ValueError("Labels, scores, and group values must be one-dimensional.")
    if labels.size == 0 or labels.shape != scores.shape or labels.shape != group_values.shape:
        raise ValueError("Labels, scores, and group values must have matching non-empty shapes.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Evaluation labels must contain only 0 and 1.")
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Predicted probabilities must be finite values between 0 and 1.")
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between 0 and 1.")
    if pd.isna(group_values).any():
        raise ValueError("Group values must be labeled before calculating metrics.")

    rows: list[dict[str, Any]] = []
    predicted_default = scores >= threshold
    approved = ~predicted_default
    for group_name in pd.unique(group_values):
        selected = group_values == group_name
        group_labels = labels[selected]
        group_predictions = predicted_default[selected]
        positive_count = int(np.sum(group_labels == 1))
        negative_count = int(np.sum(group_labels == 0))
        true_positive = int(np.sum((group_labels == 1) & group_predictions))
        false_positive = int(np.sum((group_labels == 0) & group_predictions))
        false_negative = positive_count - true_positive
        true_negative = negative_count - false_positive
        rows.append(
            {
                "model_variant": model_variant,
                "sensitive_attribute": sensitive_attribute,
                "group": str(group_name),
                "threshold": float(threshold),
                "applicant_count": int(np.sum(selected)),
                "actual_default_count": positive_count,
                "actual_nondefault_count": negative_count,
                "approved_count": int(np.sum(approved[selected])),
                "predicted_default_count": int(np.sum(group_predictions)),
                "true_positive": true_positive,
                "false_positive": false_positive,
                "false_negative": false_negative,
                "true_negative": true_negative,
                "approval_rate": float(np.mean(approved[selected])),
                "tpr": (
                    float(true_positive / positive_count)
                    if positive_count
                    else None
                ),
                "fpr": (
                    float(false_positive / negative_count)
                    if negative_count
                    else None
                ),
            }
        )
    return pd.DataFrame(rows)


def summarize_fairness_gaps(
    group_metrics: pd.DataFrame,
    *,
    minimum_group_size: int = MINIMUM_GAP_GROUP_SIZE,
) -> pd.DataFrame:
    """Report max-minus-min group gaps, excluding low-support groups."""
    required = {
        "model_variant",
        "sensitive_attribute",
        "group",
        "applicant_count",
        *FAIRNESS_METRICS,
    }
    if group_metrics.empty or not required.issubset(group_metrics.columns):
        raise ValueError("Group metrics are empty or missing required fairness fields.")
    if minimum_group_size < 1:
        raise ValueError("Minimum group size must be at least one.")

    rows: list[dict[str, Any]] = []
    groupings = group_metrics.groupby(
        ["model_variant", "sensitive_attribute"],
        sort=False,
    )
    for (model_variant, sensitive_attribute), subset in groupings:
        for metric in FAIRNESS_METRICS:
            eligible = subset.loc[
                subset["applicant_count"].ge(minimum_group_size)
                & subset[metric].notna()
            ]
            ordered = eligible.sort_values(metric)
            low = ordered.iloc[0] if not ordered.empty else None
            high = ordered.iloc[-1] if not ordered.empty else None
            gap = (
                float(high[metric] - low[metric])
                if len(ordered) >= 2
                else None
            )
            excluded_groups = subset.loc[
                ~subset["group"].isin(eligible["group"]),
                "group",
            ].astype(str).tolist()
            rows.append(
                {
                    "model_variant": model_variant,
                    "sensitive_attribute": sensitive_attribute,
                    "metric": metric,
                    "gap_max_minus_min": gap,
                    "minimum_group": str(low["group"]) if low is not None else None,
                    "minimum_rate": float(low[metric]) if low is not None else None,
                    "maximum_group": str(high["group"]) if high is not None else None,
                    "maximum_rate": float(high[metric]) if high is not None else None,
                    "eligible_group_count": int(len(eligible)),
                    "excluded_groups": json.dumps(excluded_groups),
                    "minimum_group_size": minimum_group_size,
                }
            )

    summary = pd.DataFrame(rows)
    for (sensitive_attribute, metric), indices in summary.groupby(
        ["sensitive_attribute", "metric"],
        sort=False,
    ).groups.items():
        subset = summary.loc[indices]
        gaps = subset.set_index("model_variant")["gap_max_minus_min"]
        with_gap = gaps.get("with_sensitive_features")
        without_gap = gaps.get("without_sensitive_features")
        difference = (
            float(without_gap - with_gap)
            if pd.notna(with_gap) and pd.notna(without_gap)
            else None
        )
        summary.loc[indices, "gap_without_minus_with"] = difference
    return summary


def _plot_gap_summary(gaps: pd.DataFrame, output_path: Path) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    colors = {
        "with_sensitive_features": "#2878B5",
        "without_sensitive_features": "#F28E2B",
    }
    for axis, attribute in zip(axes, ("gender", "age_band")):
        subset = gaps.loc[gaps["sensitive_attribute"].eq(attribute)]
        x_positions = np.arange(len(FAIRNESS_METRICS))
        width = 0.36
        variants = (
            (-width / 2, "with_sensitive_features"),
            (width / 2, "without_sensitive_features"),
        )
        for offset, variant in variants:
            values = (
                subset.loc[subset["model_variant"].eq(variant)]
                .set_index("metric")["gap_max_minus_min"]
                .reindex(FAIRNESS_METRICS)
            )
            axis.bar(
                x_positions + offset,
                values.to_numpy(dtype=float),
                width,
                color=colors[variant],
                label=variant.replace("_", " "),
            )
        axis.set_xticks(x_positions, [metric.upper() for metric in FAIRNESS_METRICS])
        axis.set_title("Age bands" if attribute == "age_band" else "Gender")
        axis.grid(axis="y", alpha=0.2)
    axes[0].set_ylabel("Absolute max-minus-min rate gap")
    axes[1].legend(loc="best")
    figure.suptitle("Holdout fairness gaps at the fixed 0.5 threshold")
    figure.tight_layout()
    figure.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def run_fairness_audit(project_root: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Compare holdout group rates for the standard model and a no-sensitive variant."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    model_dir = project_root / "models" / "v1"
    artifact_path = model_dir / "standard.pkl"
    manifest_path = model_dir / "checksums.sha256"
    artifact_metadata_path = model_dir / "metadata.json"
    cv_dir = project_root / "reports" / "model_selection" / "v1"
    cv_results_path = cv_dir / "training_cv_results.csv"
    cv_metadata_path = cv_dir / "training_cv_metadata.json"
    required = (
        data_path,
        indices_path,
        split_metadata_path,
        artifact_path,
        manifest_path,
        artifact_metadata_path,
        cv_results_path,
        cv_metadata_path,
    )
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f"Required fairness-audit input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    artifact_metadata = json.loads(artifact_metadata_path.read_text(encoding="utf-8"))
    cv_metadata = json.loads(cv_metadata_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the saved split.")
    if sha256_file(indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")
    if artifact_metadata.get("source_sha256") != split_metadata["source_sha256"]:
        raise ValueError("Model artifact was built from different source data.")
    if artifact_metadata.get("split_indices_sha256") != split_metadata["split_indices_sha256"]:
        raise ValueError("Model artifact was built using a different split.")
    if cv_metadata.get("holdout_used_for_model_selection"):
        raise ValueError("Model-selection metadata reports holdout use.")
    if cv_metadata.get("application_test_used", False):
        raise ValueError("Model-selection metadata reports application_test.csv use.")
    if cv_metadata.get("source_sha256") != split_metadata["source_sha256"]:
        raise ValueError("Model-selection results were generated from different source data.")
    if cv_metadata.get("split_indices_sha256") != split_metadata["split_indices_sha256"]:
        raise ValueError("Model-selection results were generated with different split indices.")

    artifact_hash = verify_checksum_manifest(artifact_path, manifest_path)
    standard_metadata = artifact_metadata.get("variants", {}).get("standard")
    if standard_metadata is None or standard_metadata.get("sha256") != artifact_hash:
        raise ValueError("Standard model metadata checksum does not match its artifact.")
    calibration_metadata = standard_metadata.get("calibration")
    if (
        not isinstance(calibration_metadata, dict)
        or calibration_metadata.get("method") != "Platt scaling (sigmoid)"
        or calibration_metadata.get("fitted_on_training_partition_only") is not True
        or calibration_metadata.get("holdout_used_for_model_selection") is not False
        or calibration_metadata.get("ensemble") is not False
    ):
        raise ValueError("CL-026 requires the training-only calibrated CL-017 standard artifact.")

    frame = pd.read_csv(data_path)
    if len(frame) != int(split_metadata["row_count"]):
        raise ValueError("Training data row count does not match split metadata.")
    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
        holdout_indices = saved_indices["test_indices"]
    X_train, y_train = prepare_features_target(frame.iloc[train_indices])
    X_holdout, y_holdout = prepare_features_target(frame.iloc[holdout_indices])
    groups = build_sensitive_groups(X_holdout)

    standard_pipeline = joblib.load(artifact_path)
    if standard_metadata.get("input_features") != X_holdout.columns.tolist():
        raise ValueError("Standard model feature schema does not match the saved training data.")
    with_probabilities = standard_pipeline.predict_proba(X_holdout)[:, 1]

    missing_sensitive = set(SENSITIVE_COLUMNS) - set(X_train.columns)
    if missing_sensitive:
        raise ValueError(f"Training features lack sensitive inputs: {sorted(missing_sensitive)}")
    X_train_reduced = exclude_sensitive_features(X_train)
    X_holdout_reduced = exclude_sensitive_features(X_holdout)
    selected_parameters = load_selected_parameters("xgboost", cv_results_path)
    if standard_metadata.get("selected_parameters") != selected_parameters:
        raise ValueError("Standard model parameters do not match saved CV selection.")
    reduced_template, _ = build_searches()["xgboost"]
    reduced_pipeline = fit_calibrated_classifier(
        reduced_template.set_params(**selected_parameters),
        X_train_reduced,
        y_train,
        int(split_metadata["random_seed"]),
    )
    without_probabilities = reduced_pipeline.predict_proba(X_holdout_reduced)[:, 1]

    group_rows: list[pd.DataFrame] = []
    for model_variant, probabilities in (
        ("with_sensitive_features", with_probabilities),
        ("without_sensitive_features", without_probabilities),
    ):
        for attribute, group_values in groups.items():
            group_rows.append(
                calculate_group_metrics(
                    y_holdout,
                    probabilities,
                    group_values,
                    threshold=DEFAULT_THRESHOLD,
                    model_variant=model_variant,
                    sensitive_attribute=attribute,
                )
            )
    group_metrics = pd.concat(group_rows, ignore_index=True)
    gap_summary = summarize_fairness_gaps(group_metrics)

    output_dir = project_root / "reports" / "fairness" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    group_metrics_path = output_dir / "fairness_group_metrics.csv"
    gap_summary_path = output_dir / "fairness_gap_summary.csv"
    plot_path = output_dir / "fairness_gap_comparison.png"
    group_metrics.to_csv(group_metrics_path, index=False)
    gap_summary.to_csv(gap_summary_path, index=False)
    _plot_gap_summary(gap_summary, plot_path)

    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "holdout_row_count": int(len(y_holdout)),
        "holdout_used_only_for_final_group_evaluation": True,
        "holdout_used_for_model_selection": False,
        "threshold_selected_on_holdout": False,
        "application_test_used": False,
        "model": "xgboost",
        "model_variants": {
            "with_sensitive_features": "checksum-verified CL-017 calibrated standard artifact",
            "without_sensitive_features": (
                "same selected XGBoost parameters and training-only sigmoid calibration; "
                "CODE_GENDER is dropped and DAYS_BIRTH is masked to all-missing so the "
                "shared preprocessor cannot derive age"
            ),
        },
        "calibration": {
            "method": "Platt scaling (sigmoid)",
            "cv_strategy": "StratifiedKFold",
            "cv_splits": int(calibration_metadata["cv_splits"]),
            "ensemble": False,
            "fitted_on_training_partition_only": True,
        },
        "selected_parameters": selected_parameters,
        "sensitive_features_removed": list(SENSITIVE_COLUMNS),
        "group_definitions": {
            "gender": "CODE_GENDER categories as recorded; missing values shown separately",
            "age_band": {
                "source": "DAYS_BIRTH converted to age in years using 365.25 days/year",
                "bins_years": list(AGE_BINS),
                "labels": list(AGE_LABELS),
                "out_of_range": "Reported as a separate group",
            },
        },
        "threshold": DEFAULT_THRESHOLD,
        "threshold_source": (
            "Fixed project evaluation threshold of 0.5; no holdout-tuned or "
            "group-specific thresholds were used."
        ),
        "decision_rule": (
            "Default risk is flagged when probability >= threshold; approval rate "
            "is the share with probability < threshold."
        ),
        "target_label": {"positive": 1, "meaning": "observed payment difficulty/default"},
        "group_gap_definition": "Absolute max-minus-min group rate among groups meeting the support rule.",
        "minimum_group_size_for_gap": MINIMUM_GAP_GROUP_SIZE,
        "low_support_groups_retained_in_group_report": True,
        "interpretation_note": (
            "Descriptive audit on one held-out split, not a legal compliance or "
            "causal fairness determination. Rates may be unstable for small groups. "
            "The no-sensitive model uses the standard model's selected hyperparameters "
            "without retuning."
        ),
        "group_metrics_file": group_metrics_path.name,
        "gap_summary_file": gap_summary_path.name,
        "gap_plot": plot_path.name,
    }
    metadata_path = output_dir / "fairness_audit_metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return group_metrics, gap_summary, metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    group_metrics, gaps, metadata = run_fairness_audit(project_root)
    print("Holdout group rates at threshold 0.5:")
    print(
        group_metrics[
            [
                "model_variant",
                "sensitive_attribute",
                "group",
                "applicant_count",
                "approval_rate",
                "tpr",
                "fpr",
            ]
        ].to_string(index=False)
    )
    print("\nMax-minus-min fairness gaps:")
    print(gaps.to_string(index=False))
    print(f"\nSaved fairness audit under {project_root / 'reports' / 'fairness' / 'v1'}")
    print(f"Holdout rows used for final evaluation: {metadata['holdout_row_count']}")


if __name__ == "__main__":
    main()
