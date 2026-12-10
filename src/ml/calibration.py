"""Calibrate saved XGBoost variants using training data only."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import StratifiedKFold

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .model_artifacts import verify_checksum_manifest
from .model_evaluation import evaluate_probabilities
from .model_selection import CV_SPLITS, build_searches
from .preprocessing import EXTERNAL_SCORE_COLUMNS, exclude_external_scores, prepare_features_target
from .splits import sha256_file

CALIBRATION_METHOD = "sigmoid"
CALIBRATION_CV_SPLITS = CV_SPLITS
VARIANT_FILES = {
    "standard": "standard.pkl",
    "thin_file": "thin_file.pkl",
}


def calibration_curve_points(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
    n_bins: int = 10,
) -> list[dict[str, float | int]]:
    """Return non-empty uniform calibration bins without storing row-level data."""
    labels = np.asarray(y_true)
    scores = np.asarray(probabilities, dtype=np.float64)
    if labels.ndim != 1 or scores.ndim != 1 or labels.shape != scores.shape:
        raise ValueError("Labels and probabilities must be matching one-dimensional arrays.")
    if labels.size == 0:
        raise ValueError("Calibration metrics require at least one observation.")
    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Calibration labels must contain only 0 and 1.")
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Calibration probabilities must be finite values between 0 and 1.")
    if n_bins < 2:
        raise ValueError("Calibration curves require at least two bins.")

    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    bin_indices = np.minimum(
        np.searchsorted(bin_edges[1:-1], scores, side="right"),
        n_bins - 1,
    )
    points = []
    for bin_index in range(n_bins):
        selected = bin_indices == bin_index
        if not selected.any():
            continue
        points.append(
            {
                "bin_index": bin_index,
                "count": int(selected.sum()),
                "mean_predicted_probability": float(scores[selected].mean()),
                "observed_default_rate": float(labels[selected].mean()),
            }
        )
    return points


def expected_calibration_error(
    y_true: np.ndarray | pd.Series,
    probabilities: np.ndarray,
    n_bins: int = 10,
) -> float:
    """Return count-weighted absolute calibration error over uniform bins."""
    labels = np.asarray(y_true)
    points = calibration_curve_points(labels, probabilities, n_bins=n_bins)
    return float(
        sum(
            point["count"]
            / labels.size
            * abs(
                point["mean_predicted_probability"]
                - point["observed_default_rate"]
            )
            for point in points
        )
    )


def fit_calibrated_classifier(
    estimator: BaseEstimator,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    random_seed: int,
) -> CalibratedClassifierCV:
    """Fit a sigmoid calibrator from out-of-fold training predictions."""
    cv = StratifiedKFold(
        n_splits=CALIBRATION_CV_SPLITS,
        shuffle=True,
        random_state=random_seed,
    )
    calibrated = CalibratedClassifierCV(
        estimator=estimator,
        method=CALIBRATION_METHOD,
        cv=cv,
        ensemble=False,
    )
    return calibrated.fit(X_train, y_train)


def _raw_estimator(model: Any) -> BaseEstimator:
    if not isinstance(model, CalibratedClassifierCV):
        return model
    if model.ensemble is not False or len(model.calibrated_classifiers_) != 1:
        raise ValueError("Expected a single full-data estimator from ensemble=False calibration.")
    return model.calibrated_classifiers_[0].estimator


def _plot_calibration_curves(
    curve_rows: list[dict[str, Any]],
    output_path: Path,
    brier_scores: dict[str, dict[str, float]],
) -> None:
    figure, axis = plt.subplots(figsize=(8, 6))
    axis.plot([0, 1], [0, 1], linestyle="--", color="black", label="Perfect calibration")
    colors = {"standard": "#1f77b4", "thin_file": "#ff7f0e"}
    phases = {"before": "uncalibrated", "after": "Platt/sigmoid"}
    for variant in VARIANT_FILES:
        for phase in ("before", "after"):
            points = [
                row
                for row in curve_rows
                if row["variant"] == variant and row["phase"] == phase
            ]
            if not points:
                continue
            axis.plot(
                [row["mean_predicted_probability"] for row in points],
                [row["observed_default_rate"] for row in points],
                marker="o",
                color=colors[variant] if phase == "before" else None,
                linestyle=":" if phase == "before" else "-",
                label=(
                    f"{variant} {phases[phase]} "
                    f"(Brier {brier_scores[variant][phase]:.4f})"
                ),
            )
    axis.set(
        xlabel="Mean predicted default probability",
        ylabel="Observed default rate",
        title="Holdout calibration curves",
        xlim=(0, 1),
        ylim=(0, 1),
    )
    axis.legend(loc="best")
    axis.grid(alpha=0.2)
    figure.tight_layout()
    figure.savefig(output_path, dpi=160)
    plt.close(figure)


def run_calibration(project_root: Path) -> dict[str, Any]:
    """Calibrate both model variants and evaluate once on the saved holdout."""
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
            raise FileNotFoundError(f"Required calibration input not found: {path}")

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
        train_indices = saved_indices["train_indices"]
        test_indices = saved_indices["test_indices"]
    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")

    X_all, y_all = prepare_features_target(frame)
    X_train = X_all.iloc[train_indices]
    X_holdout = X_all.iloc[test_indices]
    y_train = y_all.iloc[train_indices]
    y_holdout = y_all.iloc[test_indices]
    thin_X_train = exclude_external_scores(X_train)
    thin_X_holdout = exclude_external_scores(X_holdout)

    variants = metadata.get("variants", {})
    if not all(name in variants for name in VARIANT_FILES):
        raise ValueError("Model metadata must register both standard and thin-file variants.")
    search_template, _ = build_searches()["xgboost"]
    results: dict[str, Any] = {}
    curve_rows: list[dict[str, Any]] = []
    staged_models: dict[str, tuple[Path, Path, np.ndarray]] = {}
    brier_scores: dict[str, dict[str, float]] = {}

    for variant, artifact_name in VARIANT_FILES.items():
        variant_metadata = variants[variant]
        artifact_path = model_dir / artifact_name
        verified_hash = verify_checksum_manifest(artifact_path, manifest_path)
        if variant_metadata.get("sha256") != verified_hash:
            raise ValueError(f"{variant} metadata checksum does not match its artifact.")

        X_variant_train = X_train if variant == "standard" else thin_X_train
        X_variant_holdout = X_holdout if variant == "standard" else thin_X_holdout
        expected_features = variant_metadata.get("input_features")
        if expected_features != X_variant_train.columns.tolist():
            raise ValueError(f"{variant} feature schema does not match model metadata.")

        saved_model = joblib.load(artifact_path)
        raw_model = _raw_estimator(saved_model)
        raw_probabilities = raw_model.predict_proba(X_variant_holdout)[:, 1]
        metrics_before = evaluate_probabilities(y_holdout, raw_probabilities)
        metrics_before["expected_calibration_error"] = expected_calibration_error(
            y_holdout,
            raw_probabilities,
        )

        parameters = variant_metadata.get("selected_parameters")
        if not isinstance(parameters, dict):
            raise ValueError(f"Selected XGBoost parameters are missing for {variant}.")
        base_pipeline = clone(search_template).set_params(**parameters)
        calibrated_model = fit_calibrated_classifier(
            base_pipeline,
            X_variant_train,
            y_train,
            int(split_metadata["random_seed"]),
        )
        refit_raw_probabilities = (
            calibrated_model.calibrated_classifiers_[0]
            .estimator.predict_proba(X_variant_holdout)[:, 1]
        )
        if not np.allclose(raw_probabilities, refit_raw_probabilities, rtol=0, atol=1e-12):
            raise AssertionError(
                f"The full-training base estimator changed while calibrating {variant}."
            )
        calibrated_probabilities = calibrated_model.predict_proba(X_variant_holdout)[:, 1]
        metrics_after = evaluate_probabilities(y_holdout, calibrated_probabilities)
        metrics_after["expected_calibration_error"] = expected_calibration_error(
            y_holdout,
            calibrated_probabilities,
        )

        for phase, probabilities in (
            ("before", raw_probabilities),
            ("after", calibrated_probabilities),
        ):
            for point in calibration_curve_points(y_holdout, probabilities):
                curve_rows.append({"variant": variant, "phase": phase, **point})
        brier_scores[variant] = {
            "before": metrics_before["brier_score"],
            "after": metrics_after["brier_score"],
        }
        results[variant] = {
            "uncalibrated_metrics": metrics_before,
            "calibrated_metrics": metrics_after,
            "brier_score_before": metrics_before["brier_score"],
            "brier_score_after": metrics_after["brier_score"],
        }

        probe_input = X_variant_train.iloc[[0]].copy()
        expected_probe_probability = calibrated_model.predict_proba(probe_input)[:, 1]
        staged_path = model_dir / f".{artifact_name}.calibration.tmp"
        staging_verified = False
        try:
            joblib.dump(calibrated_model, staged_path, compress=3)
            reloaded_model = joblib.load(staged_path)
            reloaded_probe_probability = reloaded_model.predict_proba(probe_input)[:, 1]
            if not np.allclose(
                expected_probe_probability,
                reloaded_probe_probability,
                rtol=0,
                atol=1e-12,
            ):
                raise AssertionError(f"Reloaded calibrated {variant} predictions changed.")
            staged_models[variant] = (
                staged_path,
                artifact_path,
                expected_probe_probability,
            )
            staging_verified = True
        finally:
            if not staging_verified and staged_path.exists():
                staged_path.unlink()

    output_dir = project_root / "reports" / "calibration" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    result_document = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "random_seed": int(split_metadata["random_seed"]),
        "calibration_method": "Platt scaling (sigmoid)",
        "calibration_cv_strategy": "StratifiedKFold",
        "calibration_cv_splits": CALIBRATION_CV_SPLITS,
        "calibration_ensemble": False,
        "calibration_fit_rows": int(len(train_indices)),
        "holdout_rows": int(len(test_indices)),
        "holdout_used_only_for_final_evaluation": True,
        "variants": results,
    }
    (output_dir / "calibration_metrics.json").write_text(
        json.dumps(result_document, indent=2) + "\n",
        encoding="utf-8",
    )
    summary_rows = []
    for variant, result in results.items():
        for phase, metric_key in (
            ("before", "uncalibrated_metrics"),
            ("after", "calibrated_metrics"),
        ):
            summary_rows.append(
                {
                    "variant": variant,
                    "phase": phase,
                    **result[metric_key],
                }
            )
    pd.DataFrame(summary_rows).to_csv(
        output_dir / "calibration_metrics.csv",
        index=False,
    )
    curve_frame = pd.DataFrame(curve_rows)
    curve_frame.to_csv(output_dir / "calibration_curves.csv", index=False)
    _plot_calibration_curves(
        curve_rows,
        output_dir / "calibration_curves.png",
        brier_scores,
    )

    updated_metadata = dict(metadata)
    updated_variants = dict(variants)
    checksum_entries = {}
    staged_manifest = model_dir / ".checksums.sha256.calibration.tmp"
    staged_metadata = model_dir / ".metadata.json.calibration.tmp"
    try:
        for variant, (staged_path, artifact_path, _) in staged_models.items():
            artifact_hash = sha256_file(staged_path)
            checksum_entries[artifact_path.name] = artifact_hash
            variant_metadata = dict(updated_variants[variant])
            variant_metadata.setdefault(
                "uncalibrated_holdout_metrics",
                variant_metadata.get("holdout_metrics", {}),
            )
            variant_metadata["holdout_metrics"] = results[variant]["calibrated_metrics"]
            variant_metadata["calibration"] = {
                "method": "Platt scaling (sigmoid)",
                "cv_strategy": "StratifiedKFold",
                "cv_splits": CALIBRATION_CV_SPLITS,
                "ensemble": False,
                "fitted_on_training_partition_only": True,
                "holdout_used_for_model_selection": False,
                "brier_score_before": results[variant]["brier_score_before"],
                "brier_score_after": results[variant]["brier_score_after"],
            }
            variant_metadata["calibrated_at_utc"] = result_document["created_at_utc"]
            variant_metadata["sha256"] = artifact_hash
            variant_metadata["reload_prediction_verified"] = True
            updated_variants[variant] = variant_metadata

        updated_metadata["variants"] = updated_variants
        updated_metadata["updated_at_utc"] = result_document["created_at_utc"]
        staged_manifest.write_text(
            "".join(
                f"{checksum_entries[name]}  {name}\n"
                for name in sorted(checksum_entries)
            ),
            encoding="utf-8",
        )
        staged_metadata.write_text(
            json.dumps(updated_metadata, indent=2) + "\n",
            encoding="utf-8",
        )

        for staged_path, artifact_path, _ in staged_models.values():
            os.replace(staged_path, artifact_path)
        os.replace(staged_manifest, manifest_path)
        os.replace(staged_metadata, metadata_path)
    finally:
        for temporary_path in (
            *(staged_path for staged_path, _, _ in staged_models.values()),
            staged_manifest,
            staged_metadata,
        ):
            if temporary_path.exists():
                temporary_path.unlink()

    for variant, artifact_name in VARIANT_FILES.items():
        artifact_path = model_dir / artifact_name
        verified_hash = verify_checksum_manifest(artifact_path, manifest_path)
        updated_variant = updated_metadata["variants"][variant]
        if updated_variant["sha256"] != verified_hash:
            raise ValueError(f"Saved {variant} metadata checksum failed verification.")
        loaded_model = joblib.load(artifact_path)
        X_variant_train = X_train if variant == "standard" else thin_X_train
        probe_input = X_variant_train.iloc[[0]].copy()
        expected_probability = staged_models[variant][2]
        reloaded_probability = loaded_model.predict_proba(probe_input)[:, 1]
        if not np.allclose(expected_probability, reloaded_probability, rtol=0, atol=1e-12):
            raise AssertionError(f"Saved calibrated {variant} model failed reload verification.")

    print(f"Saved calibration results and curves: {output_dir}")
    for variant, result in results.items():
        print(
            f"{variant}: Brier {result['brier_score_before']:.5f} -> "
            f"{result['brier_score_after']:.5f}.",
            flush=True,
        )
    print("Both calibrated artifacts passed checksum and reload verification.")
    return result_document


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    run_calibration(project_root)


if __name__ == "__main__":
    main()
