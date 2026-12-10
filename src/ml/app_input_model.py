"""Tune, calibrate, and evaluate compact models for the selected form fields."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.model_selection import GridSearchCV, StratifiedKFold

from .calibration import fit_calibrated_classifier
from .model_artifacts import verify_checksum_manifest
from .model_evaluation import evaluate_probabilities
from .model_selection import CV_SPLITS, SCORING, build_searches
from .preprocessing import prepare_features_target
from .splits import DEFAULT_RANDOM_SEED, sha256_file

APP_INPUT_FEATURES = (
    "AMT_CREDIT",
    "AMT_GOODS_PRICE",
    "AMT_INCOME_TOTAL",
    "DAYS_EMPLOYED",
    "NAME_EDUCATION_TYPE",
    "OCCUPATION_TYPE",
    "ORGANIZATION_TYPE",
    "NAME_HOUSING_TYPE",
    "EXT_SOURCE_1",
    "DAYS_BIRTH",
    "CODE_GENDER",
    "FLAG_OWN_CAR",
    "NAME_FAMILY_STATUS",
    "DAYS_ID_PUBLISH",
)
EXTERNAL_APP_INPUT = "EXT_SOURCE_1"
FEATURES_BY_VARIANT = {
    "standard": APP_INPUT_FEATURES,
    "thin_file": tuple(
        feature for feature in APP_INPUT_FEATURES if feature != EXTERNAL_APP_INPUT
    ),
}


def select_app_input_features(frame: pd.DataFrame, variant: str) -> pd.DataFrame:
    """Return the approved form-field subset in its declared order."""
    if variant not in FEATURES_BY_VARIANT:
        raise ValueError(f"Unknown app-input model variant: {variant}")
    selected_features = FEATURES_BY_VARIANT[variant]
    missing_features = set(selected_features) - set(frame.columns)
    if missing_features:
        raise ValueError(f"Input data is missing selected fields: {sorted(missing_features)}")
    return frame.loc[:, list(selected_features)].copy()


def _selected_cv_results(
    search: GridSearchCV,
    variant: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Extract the best PR-AUC parameters and all candidate CV summaries."""
    results = search.cv_results_
    best_index = int(np.argmax(results["mean_test_average_precision"]))
    candidate_rows: list[dict[str, Any]] = []
    for index, parameters in enumerate(results["params"]):
        candidate_rows.append(
            {
                "variant": variant,
                "parameters": json.dumps(parameters, sort_keys=True),
                "selected_by_mean_average_precision": index == best_index,
                "cv_mean_average_precision": float(
                    results["mean_test_average_precision"][index]
                ),
                "cv_std_average_precision": float(
                    results["std_test_average_precision"][index]
                ),
                "cv_mean_roc_auc": float(results["mean_test_roc_auc"][index]),
                "cv_std_roc_auc": float(results["std_test_roc_auc"][index]),
                "cv_mean_brier_score": float(
                    -results["mean_test_neg_brier_score"][index]
                ),
            }
        )
    return dict(results["params"][best_index]), candidate_rows


def _read_existing_calibrated_metrics(
    project_root: Path,
    source_sha256: str,
    split_indices_sha256: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    metrics_path = project_root / "reports" / "calibration" / "v1" / "calibration_metrics.json"
    model_metadata_path = project_root / "models" / "v1" / "metadata.json"
    if not metrics_path.is_file() or not model_metadata_path.is_file():
        raise FileNotFoundError("Existing calibrated model comparison artifacts are missing.")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    model_metadata = json.loads(model_metadata_path.read_text(encoding="utf-8"))
    for document in (metrics, model_metadata):
        if document.get("source_sha256") != source_sha256:
            raise ValueError("Existing model metrics use different source data.")
        if document.get("split_indices_sha256") != split_indices_sha256:
            raise ValueError("Existing model metrics use different split indices.")
    model_dir = project_root / "models" / "v1"
    manifest_path = model_dir / "checksums.sha256"
    for variant, filename in (
        ("standard", "standard.pkl"),
        ("thin_file", "thin_file.pkl"),
    ):
        variant_metadata = model_metadata.get("variants", {}).get(variant, {})
        artifact_path = model_dir / filename
        if variant_metadata.get("artifact_file") != filename:
            raise ValueError(f"Existing {variant} metadata references an unexpected artifact.")
        verified_hash = verify_checksum_manifest(artifact_path, manifest_path)
        if variant_metadata.get("sha256") != verified_hash:
            raise ValueError(f"Existing {variant} metadata checksum does not match its artifact.")
    return metrics, model_metadata


def run_app_input_model(project_root: Path) -> dict[str, Any]:
    """Train app-input standard/thin-file candidates and evaluate the holdout once."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    cv_metadata_path = project_root / "reports" / "model_selection" / "v1" / "training_cv_metadata.json"
    for path in (data_path, indices_path, split_metadata_path, cv_metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required app-input model input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    cv_metadata = json.loads(cv_metadata_path.read_text(encoding="utf-8"))
    source_hash = sha256_file(data_path)
    split_hash = sha256_file(indices_path)
    if source_hash != split_metadata["source_sha256"] or source_hash != cv_metadata[
        "source_sha256"
    ]:
        raise ValueError("Training data does not match the saved split and CV provenance.")
    if split_hash != split_metadata["split_indices_sha256"] or split_hash != cv_metadata[
        "split_indices_sha256"
    ]:
        raise ValueError("Saved model-selection results use different split indices.")
    if cv_metadata.get("holdout_used_for_model_selection"):
        raise ValueError("Model-selection metadata reports holdout use.")
    if set(APP_INPUT_FEATURES) & {"TARGET", "SK_ID_CURR"}:
        raise ValueError("Target and applicant identifier must not be model inputs.")

    full_metrics, full_model_metadata = _read_existing_calibrated_metrics(
        project_root,
        source_hash,
        split_hash,
    )
    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
        holdout_indices = saved_indices["test_indices"]
    frame = pd.read_csv(data_path)
    if len(frame) != int(split_metadata["row_count"]):
        raise ValueError("Training data row count does not match split metadata.")
    X_all, y_all = prepare_features_target(frame)
    X_train = X_all.iloc[train_indices]
    X_holdout = X_all.iloc[holdout_indices]
    y_train = y_all.iloc[train_indices]
    y_holdout = y_all.iloc[holdout_indices]
    if full_metrics.get("holdout_rows") != len(holdout_indices):
        raise ValueError("Existing calibrated metrics use a different holdout size.")

    pipeline_template, parameter_grid = build_searches()["xgboost"]
    splitter = StratifiedKFold(
        n_splits=CV_SPLITS,
        shuffle=True,
        random_state=DEFAULT_RANDOM_SEED,
    )
    candidate_rows: list[dict[str, Any]] = []
    candidate_parameters: dict[str, dict[str, Any]] = {}
    candidate_metrics: dict[str, dict[str, Any]] = {}
    artifact_hashes: dict[str, str] = {}
    temporary_artifacts: dict[str, Path] = {}
    model_dir = project_root / "models" / "app_input" / "v1"
    report_dir = project_root / "reports" / "app_input_model" / "v1"
    model_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now(timezone.utc).isoformat()

    try:
        for variant, features in FEATURES_BY_VARIANT.items():
            X_train_variant = select_app_input_features(X_train, variant)
            X_holdout_variant = select_app_input_features(X_holdout, variant)
            search = GridSearchCV(
                estimator=clone(pipeline_template),
                param_grid=parameter_grid,
                scoring=SCORING,
                refit=False,
                cv=splitter,
                n_jobs=1,
                pre_dispatch=1,
                error_score="raise",
                return_train_score=False,
            )
            print(
                f"Tuning app-input {variant}: {len(list(parameter_grid.values())[0])} "
                f"depths x {CV_SPLITS} training folds.",
                flush=True,
            )
            search.fit(X_train_variant, y_train)
            parameters, rows = _selected_cv_results(search, variant)
            candidate_rows.extend(rows)
            candidate_parameters[variant] = parameters

            estimator = clone(pipeline_template).set_params(**parameters)
            calibrated_model = fit_calibrated_classifier(
                estimator,
                X_train_variant,
                y_train,
                int(split_metadata["random_seed"]),
            )
            probabilities = calibrated_model.predict_proba(X_holdout_variant)[:, 1]
            metrics = evaluate_probabilities(y_holdout, probabilities)
            candidate_metrics[variant] = metrics

            filename = "standard.pkl" if variant == "standard" else "thin_file.pkl"
            temporary_path = model_dir / f".{filename}.candidate.tmp"
            temporary_artifacts[variant] = temporary_path
            joblib.dump(calibrated_model, temporary_path, compress=3)
            reloaded_model = joblib.load(temporary_path)
            probe = X_train_variant.iloc[[0]].copy()
            expected_probe = calibrated_model.predict_proba(probe)[:, 1]
            actual_probe = reloaded_model.predict_proba(probe)[:, 1]
            if not np.allclose(expected_probe, actual_probe, rtol=0, atol=1e-12):
                raise AssertionError(f"Reloaded app-input {variant} model changed its probe score.")
            artifact_hashes[variant] = sha256_file(temporary_path)
            print(
                f"Evaluated app-input {variant}: "
                f"ROC-AUC={metrics['roc_auc']:.5f}, "
                f"PR-AUC={metrics['pr_auc_average_precision']:.5f}.",
                flush=True,
            )

        cv_frame = pd.DataFrame(candidate_rows)
        cv_results_path = report_dir / "app_input_cv_results.csv"
        cv_frame.to_csv(cv_results_path, index=False)
        cv_metadata = {
            "created_at_utc": created_at,
            "source_file": data_path.name,
            "source_sha256": source_hash,
            "split_indices_sha256": split_hash,
            "training_rows": int(len(train_indices)),
            "holdout_rows": int(len(holdout_indices)),
            "holdout_used_for_model_selection": False,
            "application_test_used": False,
            "cv_strategy": "StratifiedKFold",
            "cv_splits": CV_SPLITS,
            "random_seed": DEFAULT_RANDOM_SEED,
            "selection_metric": "average_precision",
            "candidate_depths": list(parameter_grid["classifier__max_depth"]),
            "selected_features": list(APP_INPUT_FEATURES),
            "variant_features": {
                variant: list(features)
                for variant, features in FEATURES_BY_VARIANT.items()
            },
            "variants": {
                variant: {
                    "selected_parameters": candidate_parameters[variant],
                    "selected_cv_mean_average_precision": next(
                        row["cv_mean_average_precision"]
                        for row in candidate_rows
                        if row["variant"] == variant
                        and row["selected_by_mean_average_precision"]
                    ),
                    "holdout_metrics": candidate_metrics[variant],
                }
                for variant in FEATURES_BY_VARIANT
            },
            "scikit_learn_version": sklearn.__version__,
            "xgboost_version": xgboost.__version__,
        }
        cv_metadata_path_out = report_dir / "app_input_model_metadata.json"
        cv_metadata_path_out.write_text(
            json.dumps(cv_metadata, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )

        metric_rows: list[dict[str, Any]] = []
        existing_variants = full_model_metadata.get("variants", {})
        for variant in FEATURES_BY_VARIANT:
            full_variant = "standard" if variant == "standard" else "thin_file"
            full_metrics_variant = full_metrics["variants"][full_variant]["calibrated_metrics"]
            original_input_count = len(
                existing_variants[full_variant]["input_features"]
            )
            for label, count, metrics in (
                (
                    f"existing_{full_variant}",
                    original_input_count,
                    full_metrics_variant,
                ),
                (
                    f"app_input_{variant}",
                    len(FEATURES_BY_VARIANT[variant]),
                    candidate_metrics[variant],
                ),
            ):
                metric_rows.append(
                    {
                        "model": label,
                        "input_feature_count": count,
                        "roc_auc": metrics["roc_auc"],
                        "pr_auc_average_precision": metrics["pr_auc_average_precision"],
                        "recall_at_0_5": metrics["recall"],
                        "brier_score": metrics["brier_score"],
                        "f1_at_0_5": metrics["f1"],
                    }
                )
        comparison_frame = pd.DataFrame(metric_rows)
        comparison_path = report_dir / "app_input_holdout_comparison.csv"
        comparison_frame.to_csv(comparison_path, index=False)

        variants_metadata: dict[str, Any] = {}
        checksum_lines: list[str] = []
        for variant, features in FEATURES_BY_VARIANT.items():
            filename = "standard.pkl" if variant == "standard" else "thin_file.pkl"
            checksum = artifact_hashes[variant]
            checksum_lines.append(f"{checksum}  {filename}\n")
            variants_metadata[variant] = {
                "model": "xgboost",
                "artifact_file": filename,
                "input_features": list(features),
                "excluded_features": (
                    [EXTERNAL_APP_INPUT] if variant == "thin_file" else []
                ),
                "selected_parameters": candidate_parameters[variant],
                "selection_metric": "average_precision",
                "cv_strategy": "StratifiedKFold",
                "cv_splits": CV_SPLITS,
                "calibration": {
                    "method": "Platt scaling (sigmoid)",
                    "cv_splits": CV_SPLITS,
                    "ensemble": False,
                    "fitted_on_training_partition_only": True,
                },
                "holdout_metrics": candidate_metrics[variant],
                "evaluation_threshold": 0.5,
                "sha256": checksum,
                "reload_prediction_verified": True,
            }

        artifact_metadata: dict[str, Any] = {
            "version": "app_input_v1",
            "created_at_utc": created_at,
            "source_file": data_path.name,
            "source_sha256": source_hash,
            "split_indices_sha256": split_hash,
            "random_seed": int(split_metadata["random_seed"]),
            "target_column": "TARGET",
            "selected_form_fields": list(APP_INPUT_FEATURES),
            "sensitive_fields_optional": ["DAYS_BIRTH", "CODE_GENDER"],
            "not_integrated_into_current_api": False,
            "fairness_audit_status": (
                "CL-026 evaluated the full-input artifacts; compact variants need "
                "a separate fairness evaluation before deployment."
            ),
            "variants": variants_metadata,
        }
        staged_metadata = model_dir / ".metadata.json.candidate.tmp"
        staged_checksums = model_dir / ".checksums.sha256.candidate.tmp"
        staged_metadata.write_text(
            json.dumps(artifact_metadata, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        staged_checksums.write_text(
            "".join(sorted(checksum_lines)),
            encoding="utf-8",
        )
        for variant, temporary_path in temporary_artifacts.items():
            filename = variants_metadata[variant]["artifact_file"]
            os.replace(temporary_path, model_dir / filename)
        os.replace(staged_checksums, model_dir / "checksums.sha256")
        os.replace(staged_metadata, model_dir / "metadata.json")
        temporary_artifacts.clear()
        for variant, metadata in variants_metadata.items():
            filename = metadata["artifact_file"]
            verified_hash = verify_checksum_manifest(
                model_dir / filename,
                model_dir / "checksums.sha256",
            )
            if metadata["sha256"] != verified_hash:
                raise ValueError(f"Saved app-input {variant} metadata checksum failed verification.")

        evaluation = {
            "created_at_utc": created_at,
            "source_file": data_path.name,
            "source_sha256": source_hash,
            "split_indices_sha256": split_hash,
            "holdout_rows": int(len(holdout_indices)),
            "holdout_used_only_for_final_evaluation": True,
            "application_test_used": False,
            "threshold": 0.5,
            "candidate_models": {
                variant: {
                    "selected_parameters": candidate_parameters[variant],
                    "metrics": candidate_metrics[variant],
                }
                for variant in FEATURES_BY_VARIANT
            },
            "comparison_file": comparison_path.name,
            "cv_results_file": cv_results_path.name,
        }
        (report_dir / "app_input_holdout_metrics.json").write_text(
            json.dumps(evaluation, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        return evaluation
    finally:
        for temporary_path in temporary_artifacts.values():
            if temporary_path.exists():
                temporary_path.unlink()


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    evaluation = run_app_input_model(project_root)
    print("\nApp-input model candidates evaluated on the saved holdout:")
    comparison_path = (
        project_root
        / "reports"
        / "app_input_model"
        / "v1"
        / evaluation["comparison_file"]
    )
    print(pd.read_csv(comparison_path).to_string(index=False))
    print(f"\nCandidate artifacts are separate under {project_root / 'models' / 'app_input' / 'v1'}")
    print("The current API models were not replaced.")


if __name__ == "__main__":
    main()
