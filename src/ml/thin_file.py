"""Train, evaluate and save the XGBoost thin-file variant."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import lightgbm
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.model_selection import GridSearchCV, StratifiedKFold

from .model_artifacts import verify_checksum_manifest
from .model_evaluation import evaluate_probabilities
from .model_selection import (
    CV_SPLITS,
    SCORING,
    build_searches,
    load_selected_parameters,
)
from .preprocessing import EXTERNAL_SCORE_COLUMNS, exclude_external_scores, prepare_features_target
from .splits import DEFAULT_RANDOM_SEED, sha256_file

MODEL_NAME = "xgboost"
ARTIFACT_FILENAME = "thin_file.pkl"


def _read_model_metadata(metadata_path: Path) -> dict[str, Any]:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if "variants" in metadata:
        return metadata

    common_keys = {
        "version",
        "created_at_utc",
        "source_file",
        "source_sha256",
        "split_indices_sha256",
        "random_seed",
        "target_column",
        "library_versions",
    }
    return {
        **{key: value for key, value in metadata.items() if key in common_keys},
        "variants": {
            "standard": {
                key: value for key, value in metadata.items() if key not in common_keys
            }
        },
    }


def _cv_results_frame(search: GridSearchCV) -> pd.DataFrame:
    results = search.cv_results_
    best_index = int(np.argmax(results["mean_test_average_precision"]))
    rows = []
    for index, parameters in enumerate(results["params"]):
        rows.append(
            {
                "model": MODEL_NAME,
                "parameters": json.dumps(parameters, sort_keys=True),
                "best_by_mean_average_precision": index == best_index,
                "cv_mean_average_precision": float(results["mean_test_average_precision"][index]),
                "cv_std_average_precision": float(results["std_test_average_precision"][index]),
                "cv_mean_roc_auc": float(results["mean_test_roc_auc"][index]),
                "cv_std_roc_auc": float(results["std_test_roc_auc"][index]),
                "cv_mean_accuracy": float(results["mean_test_accuracy"][index]),
                "cv_mean_precision": float(results["mean_test_precision"][index]),
                "cv_mean_recall": float(results["mean_test_recall"][index]),
                "cv_mean_f1": float(results["mean_test_f1"][index]),
                "cv_mean_brier_score": float(-results["mean_test_neg_brier_score"][index]),
            }
        )
    return pd.DataFrame(rows).sort_values("cv_mean_average_precision", ascending=False)


def run_thin_file_experiment(project_root: Path) -> dict[str, Any]:
    """Run equal-budget training-only CV and one final holdout evaluation."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    split_indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    model_dir = project_root / "models" / "v1"
    standard_model_path = model_dir / "standard.pkl"
    checksum_path = model_dir / "checksums.sha256"
    metadata_path = model_dir / "metadata.json"
    cv_dir = project_root / "reports" / "model_selection" / "v1"
    standard_cv_path = cv_dir / "training_cv_results.csv"
    standard_cv_metadata_path = cv_dir / "training_cv_metadata.json"
    standard_metrics_path = cv_dir / "holdout_metrics.json"
    required = (
        data_path,
        split_indices_path,
        split_metadata_path,
        standard_model_path,
        checksum_path,
        metadata_path,
        standard_cv_path,
        standard_cv_metadata_path,
        standard_metrics_path,
    )
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f"Required thin-file input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    standard_cv_metadata = json.loads(standard_cv_metadata_path.read_text(encoding="utf-8"))
    standard_metrics = json.loads(standard_metrics_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the saved split.")
    if sha256_file(split_indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")
    if standard_cv_metadata["holdout_used_for_model_selection"]:
        raise ValueError("The standard CV used the holdout; refusing thin-file comparison.")
    if standard_metrics["split_indices_sha256"] != split_metadata["split_indices_sha256"]:
        raise ValueError("Standard holdout metrics use a different split.")
    standard_hash = verify_checksum_manifest(standard_model_path, checksum_path)

    with np.load(split_indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
        test_indices = saved_indices["test_indices"]
    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")
    X, y = prepare_features_target(frame)
    if any(column not in X.columns for column in EXTERNAL_SCORE_COLUMNS):
        raise ValueError("The standard feature table is missing an EXT_SOURCE column.")
    X_train = exclude_external_scores(X.iloc[train_indices])
    X_holdout = exclude_external_scores(X.iloc[test_indices])
    y_train = y.iloc[train_indices]
    y_holdout = y.iloc[test_indices]

    pipeline_template, param_grid = build_searches()[MODEL_NAME]
    cv = StratifiedKFold(
        n_splits=CV_SPLITS,
        shuffle=True,
        random_state=DEFAULT_RANDOM_SEED,
    )
    search = GridSearchCV(
        estimator=pipeline_template,
        param_grid=param_grid,
        scoring=SCORING,
        refit=False,
        cv=cv,
        n_jobs=1,
        pre_dispatch=1,
        error_score="raise",
        return_train_score=False,
    )
    print(
        f"Cross-validating thin-file XGBoost: 3 candidates x {CV_SPLITS} folds.",
        flush=True,
    )
    search.fit(X_train, y_train)

    results_dir = project_root / "reports" / "model_selection" / "v1"
    cv_results_path = results_dir / "thin_file_cv_results.csv"
    cv_metadata_path = results_dir / "thin_file_cv_metadata.json"
    results_frame = _cv_results_frame(search)
    results_frame.to_csv(cv_results_path, index=False)
    cv_metadata = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "variant": "thin_file",
        "excluded_features": list(EXTERNAL_SCORE_COLUMNS),
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "random_seed": DEFAULT_RANDOM_SEED,
        "cv_strategy": "StratifiedKFold",
        "cv_splits": CV_SPLITS,
        "tuning_candidates": 3,
        "selection_metric": "average_precision",
        "train_row_count": int(len(train_indices)),
        "holdout_row_count": int(len(test_indices)),
        "holdout_used_for_model_selection": False,
        "lightgbm_version": lightgbm.__version__,
        "xgboost_version": xgboost.__version__,
        "scikit_learn_version": sklearn.__version__,
        "results_file": cv_results_path.name,
    }
    cv_metadata_path.write_text(json.dumps(cv_metadata, indent=2) + "\n", encoding="utf-8")

    parameters = load_selected_parameters(MODEL_NAME, cv_results_path)
    final_pipeline = clone(pipeline_template).set_params(**parameters)
    fit_started = time.perf_counter()
    final_pipeline.fit(X_train, y_train)
    fit_seconds = time.perf_counter() - fit_started
    probabilities = final_pipeline.predict_proba(X_holdout)[:, 1]
    thin_metrics = evaluate_probabilities(y_holdout, probabilities)

    thin_evaluation = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "variant": "thin_file",
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "random_seed": DEFAULT_RANDOM_SEED,
        "train_row_count": int(len(train_indices)),
        "holdout_row_count": int(len(test_indices)),
        "excluded_features": list(EXTERNAL_SCORE_COLUMNS),
        "selected_parameters": parameters,
        "fit_seconds": fit_seconds,
        "threshold": 0.5,
        "holdout_used_only_for_final_evaluation": True,
        "metrics": thin_metrics,
    }
    evaluation_json = results_dir / "thin_file_holdout_metrics.json"
    evaluation_json.write_text(json.dumps(thin_evaluation, indent=2) + "\n", encoding="utf-8")

    standard_row = next(
        model for model in standard_metrics["models"] if model["model"] == MODEL_NAME
    )
    metric_names = (
        "accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "pr_auc_average_precision",
        "brier_score",
        "ks_statistic",
    )
    comparison = []
    for variant, metrics in (
        ("standard", standard_row["metrics"]),
        ("thin_file", thin_metrics),
    ):
        comparison.append(
            {
                "variant": variant,
                **{metric: metrics[metric] for metric in metric_names},
                "confusion_matrix": json.dumps(metrics["confusion_matrix"]),
            }
        )
    comparison_path = results_dir / "feature_variant_comparison.csv"
    pd.DataFrame(comparison).to_csv(comparison_path, index=False)
    results_dir.joinpath("thin_file_holdout_metrics.csv").write_text(
        pd.DataFrame(comparison[1:]).to_csv(index=False),
        encoding="utf-8",
    )

    probe_input = X_train.iloc[[0]].copy()
    expected_probability = final_pipeline.predict_proba(probe_input)[:, 1]
    thin_model_path = model_dir / ARTIFACT_FILENAME
    joblib.dump(final_pipeline, thin_model_path, compress=3)
    thin_hash = sha256_file(thin_model_path)
    checksum_entries = {
        "standard.pkl": standard_hash,
        ARTIFACT_FILENAME: thin_hash,
    }
    checksum_path.write_text(
        "".join(f"{checksum_entries[name]}  {name}\n" for name in sorted(checksum_entries)),
        encoding="utf-8",
    )
    verify_checksum_manifest(standard_model_path, checksum_path)
    verified_thin_hash = verify_checksum_manifest(thin_model_path, checksum_path)

    reloaded_pipeline = joblib.load(thin_model_path)
    reloaded_probability = reloaded_pipeline.predict_proba(probe_input)[:, 1]
    if not np.allclose(expected_probability, reloaded_probability, rtol=0, atol=1e-12):
        raise AssertionError("Reloaded thin-file model prediction differs from the in-memory pipeline.")

    metadata = _read_model_metadata(metadata_path)
    standard_metadata = metadata["variants"].get("standard")
    if standard_metadata is None or standard_metadata["sha256"] != standard_hash:
        raise ValueError("Standard model metadata does not match its verified checksum.")
    metadata.setdefault("library_versions", {})["lightgbm"] = lightgbm.__version__
    metadata["library_versions"]["xgboost"] = xgboost.__version__
    metadata["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    metadata["variants"]["thin_file"] = {
        "model": MODEL_NAME,
        "artifact_file": ARTIFACT_FILENAME,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "train_row_count": int(len(train_indices)),
        "input_features": X_train.columns.tolist(),
        "excluded_features": list(EXTERNAL_SCORE_COLUMNS),
        "selected_parameters": parameters,
        "selection_metric": cv_metadata["selection_metric"],
        "cv_strategy": cv_metadata["cv_strategy"],
        "cv_splits": int(cv_metadata["cv_splits"]),
        "holdout_metrics": thin_metrics,
        "evaluation_threshold": 0.5,
        "calibration": "not applied; calibration is tracked in CL-017",
        "sha256": verified_thin_hash,
        "reload_prediction_verified": True,
    }
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print(
        f"Thin-file holdout: ROC-AUC={thin_metrics['roc_auc']:.5f}, "
        f"PR-AUC(AP)={thin_metrics['pr_auc_average_precision']:.5f}, "
        f"F1={thin_metrics['f1']:.5f}, confusion_matrix={thin_metrics['confusion_matrix']}",
        flush=True,
    )
    print(f"Saved thin-file artifact: {thin_model_path}")
    print(f"Saved standard/thin-file comparison: {comparison_path}")
    print("Both model checksums and the thin-file reload prediction verified.")
    return thin_evaluation


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    run_thin_file_experiment(project_root)


if __name__ == "__main__":
    main()
