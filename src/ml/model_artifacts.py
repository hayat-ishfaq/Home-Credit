"""Save and verify the winning, project-built model pipeline."""

from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import lightgbm
import numpy as np
import pandas as pd
import sklearn
import xgboost

from .model_selection import build_searches, load_selected_parameters
from .preprocessing import prepare_features_target
from .splits import sha256_file

MODEL_NAME = "xgboost"
MODEL_FILENAME = "standard.pkl"


def verify_checksum_manifest(model_path: Path, manifest_path: Path) -> str:
    """Verify the manifest contains the current SHA-256 for the given artifact."""
    expected_hash = None
    expected_filename = None
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) == 2 and parts[1].strip().lstrip("*") == model_path.name:
            expected_hash, expected_filename = parts[0], model_path.name
            break
    if expected_hash is None or expected_filename is None:
        raise ValueError(f"No checksum entry found for {model_path.name}.")

    actual_hash = sha256_file(model_path)
    if actual_hash != expected_hash:
        raise ValueError(f"SHA-256 verification failed for {model_path.name}.")
    return actual_hash


def _preserve_existing_thin_variant(
    model_dir: Path,
    metadata_path: Path,
    manifest_path: Path,
    source_sha256: str,
    split_indices_sha256: str,
) -> tuple[dict[str, Any] | None, str | None]:
    thin_model_path = model_dir / "thin_file.pkl"
    if not metadata_path.is_file():
        if thin_model_path.exists():
            raise ValueError("Thin-file artifact exists without registered metadata.")
        return None, None

    existing_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if existing_metadata.get("source_sha256") != source_sha256:
        raise ValueError("Existing model metadata belongs to different source data.")
    if existing_metadata.get("split_indices_sha256") != split_indices_sha256:
        raise ValueError("Existing model metadata belongs to a different split.")

    variants = existing_metadata.get("variants", {})
    thin_metadata = variants.get("thin_file")
    if thin_metadata is None:
        if thin_model_path.exists():
            raise ValueError("Thin-file artifact exists without registered variant metadata.")
        return None, None
    if not thin_model_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError("Thin-file artifact or checksum manifest is missing.")

    thin_hash = verify_checksum_manifest(thin_model_path, manifest_path)
    if thin_metadata.get("sha256") != thin_hash:
        raise ValueError("Thin-file metadata checksum does not match the artifact.")
    return thin_metadata, thin_hash


def save_winning_pipeline(project_root: Path) -> dict[str, Any]:
    """Fit the CV-selected XGBoost pipeline on train rows and persist its artifact."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    split_indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    cv_dir = project_root / "reports" / "model_selection" / "v1"
    cv_results_path = cv_dir / "training_cv_results.csv"
    cv_metadata_path = cv_dir / "training_cv_metadata.json"
    holdout_metrics_path = cv_dir / "holdout_metrics.json"
    required = (
        data_path,
        split_indices_path,
        split_metadata_path,
        cv_results_path,
        cv_metadata_path,
        holdout_metrics_path,
    )
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(f"Required model artifact input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    cv_metadata = json.loads(cv_metadata_path.read_text(encoding="utf-8"))
    evaluation = json.loads(holdout_metrics_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the saved split.")
    if sha256_file(split_indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")
    if cv_metadata["holdout_used_for_model_selection"]:
        raise ValueError("The holdout was used during tuning; refusing to save this model.")
    if evaluation["source_sha256"] != split_metadata["source_sha256"]:
        raise ValueError("Holdout metrics were produced from a different source dataset.")
    if evaluation["split_indices_sha256"] != split_metadata["split_indices_sha256"]:
        raise ValueError("Holdout metrics were produced using a different split.")
    if cv_metadata["split_indices_sha256"] != split_metadata["split_indices_sha256"]:
        raise ValueError("CV results were produced using a different split.")

    evaluated_model = next(
        (model for model in evaluation["models"] if model["model"] == MODEL_NAME),
        None,
    )
    if evaluated_model is None:
        raise ValueError(f"Final holdout metrics do not include {MODEL_NAME}.")

    model_dir = project_root / "models" / "v1"
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / MODEL_FILENAME
    thin_metadata, thin_hash = _preserve_existing_thin_variant(
        model_dir,
        model_dir / "metadata.json",
        model_dir / "checksums.sha256",
        split_metadata["source_sha256"],
        split_metadata["split_indices_sha256"],
    )

    with np.load(split_indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")
    X_train, y_train = prepare_features_target(frame.iloc[train_indices])

    parameters = load_selected_parameters(MODEL_NAME, cv_results_path)
    if parameters != evaluated_model["selected_parameters"]:
        raise ValueError("Saved holdout evaluation does not match the CV-selected configuration.")
    model_template, _ = build_searches()[MODEL_NAME]
    pipeline = model_template.set_params(**parameters)
    pipeline.fit(X_train, y_train)

    probe_input = X_train.iloc[[0]].copy()
    expected_probability = pipeline.predict_proba(probe_input)[:, 1]

    manifest_path = model_dir / "checksums.sha256"
    metadata_path = model_dir / "metadata.json"
    joblib.dump(pipeline, model_path, compress=3)

    model_hash = sha256_file(model_path)
    checksum_entries = {model_path.name: model_hash}
    if thin_hash is not None:
        checksum_entries["thin_file.pkl"] = thin_hash
    manifest_path.write_text(
        "".join(f"{checksum_entries[name]}  {name}\n" for name in sorted(checksum_entries)),
        encoding="utf-8",
    )
    verified_hash = verify_checksum_manifest(model_path, manifest_path)
    if thin_hash is not None:
        verify_checksum_manifest(model_dir / "thin_file.pkl", manifest_path)

    loaded_pipeline = joblib.load(model_path)
    reloaded_probability = loaded_pipeline.predict_proba(probe_input)[:, 1]
    if not np.allclose(expected_probability, reloaded_probability, rtol=0, atol=1e-12):
        raise AssertionError("Reloaded model prediction differs from the in-memory pipeline.")

    variant_metadata: dict[str, Any] = {
        "model": MODEL_NAME,
        "artifact_file": MODEL_FILENAME,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "train_row_count": int(len(train_indices)),
        "input_features": X_train.columns.tolist(),
        "selected_parameters": parameters,
        "selection_metric": cv_metadata["selection_metric"],
        "cv_strategy": cv_metadata["cv_strategy"],
        "cv_splits": int(cv_metadata["cv_splits"]),
        "holdout_metrics": evaluated_model["metrics"],
        "evaluation_threshold": float(evaluation["evaluation_threshold"]),
        "calibration": "not applied; calibration is tracked in CL-017",
        "sha256": verified_hash,
        "reload_prediction_verified": True,
    }
    metadata: dict[str, Any] = {
        "version": "v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "random_seed": int(split_metadata["random_seed"]),
        "target_column": "TARGET",
        "library_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
            "xgboost": xgboost.__version__,
            "lightgbm": lightgbm.__version__,
        },
        "variants": {"standard": variant_metadata},
    }
    if thin_metadata is not None:
        metadata["variants"]["thin_file"] = thin_metadata
    metadata["updated_at_utc"] = metadata["created_at_utc"]
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print(f"Saved model: {model_path}")
    print(f"SHA-256 verified: {verified_hash}")
    print("Reloaded pipeline reproduced the fixed-input probability.")
    return metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    save_winning_pipeline(project_root)


if __name__ == "__main__":
    main()
