"""Training-only cross-validation for the lab models and booster candidates."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import lightgbm
import xgboost
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import make_scorer, precision_score
from sklearn.model_selection import GridSearchCV, ParameterGrid, StratifiedKFold
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from .preprocessing import build_preprocessor, prepare_features_target
from .splits import DEFAULT_RANDOM_SEED, sha256_file

CV_SPLITS = 3
SCORING = {
    "average_precision": "average_precision",
    "roc_auc": "roc_auc",
    "accuracy": "accuracy",
    "precision": make_scorer(precision_score, zero_division=0),
    "recall": "recall",
    "f1": "f1",
    "neg_brier_score": "neg_brier_score",
}


def build_searches() -> dict[str, tuple[Pipeline, dict[str, list[float | int]]]]:
    """Create equally sized, pipeline-based tuning grids for each model."""
    searches: dict[str, tuple[Pipeline, dict[str, list[float | int]]]] = {}

    logistic_pipeline = Pipeline(
        steps=[
            ("preprocessing", build_preprocessor()),
            (
                "classifier",
                LogisticRegression(
                    solver="liblinear",
                    max_iter=1000,
                    random_state=DEFAULT_RANDOM_SEED,
                ),
            ),
        ]
    )
    searches["logistic_regression"] = (
        logistic_pipeline,
        {"classifier__C": [0.1, 1.0, 10.0]},
    )

    lightgbm_pipeline = Pipeline(
        steps=[
            ("preprocessing", build_preprocessor()),
            (
                "classifier",
                LGBMClassifier(
                    n_estimators=250,
                    learning_rate=0.05,
                    random_state=DEFAULT_RANDOM_SEED,
                    n_jobs=1,
                    verbosity=-1,
                ),
            ),
        ]
    )
    searches["lightgbm"] = (
        lightgbm_pipeline,
        {"classifier__num_leaves": [15, 31, 63]},
    )

    xgboost_pipeline = Pipeline(
        steps=[
            ("preprocessing", build_preprocessor()),
            (
                "classifier",
                XGBClassifier(
                    n_estimators=250,
                    learning_rate=0.05,
                    subsample=0.9,
                    colsample_bytree=0.9,
                    eval_metric="logloss",
                    tree_method="hist",
                    n_jobs=1,
                    random_state=DEFAULT_RANDOM_SEED,
                    verbosity=0,
                ),
            ),
        ]
    )
    searches["xgboost"] = (
        xgboost_pipeline,
        {"classifier__max_depth": [3, 5, 7]},
    )

    candidate_counts = {len(list(ParameterGrid(grid))) for _, grid in searches.values()}
    if candidate_counts != {3}:
        raise RuntimeError("Each model must receive the same three-candidate tuning budget.")
    return searches


def load_selected_parameters(model_name: str, cv_results_path: Path) -> dict[str, object]:
    """Load a model's selected parameter set from saved training-only CV results."""
    results = pd.read_csv(cv_results_path)
    selected = results.loc[
        results["model"].eq(model_name)
        & results["best_by_mean_average_precision"].astype(bool)
    ]
    if len(selected) != 1:
        raise ValueError(f"Expected exactly one selected CV configuration for {model_name}.")
    return json.loads(selected.iloc[0]["parameters"])


def run_training_cv(project_root: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    """Tune on saved training indices only and persist CV evidence, not models."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    if not data_path.is_file():
        raise FileNotFoundError(f"Training data not found: {data_path}")
    if not indices_path.is_file() or not split_metadata_path.is_file():
        raise FileNotFoundError("Saved train/test split is missing; run python -m src.ml.splits first.")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    if sha256_file(data_path) != split_metadata["source_sha256"]:
        raise ValueError("Training data does not match the dataset used to create the saved split.")
    if sha256_file(indices_path) != split_metadata["split_indices_sha256"]:
        raise ValueError("Saved split indices do not match split metadata.")

    frame = pd.read_csv(data_path)
    if len(frame) != split_metadata["row_count"]:
        raise ValueError("Training data row count does not match split metadata.")
    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
    training_frame = frame.iloc[train_indices]
    X_train, y_train = prepare_features_target(training_frame)

    cv = StratifiedKFold(
        n_splits=CV_SPLITS,
        shuffle=True,
        random_state=DEFAULT_RANDOM_SEED,
    )
    results: list[dict[str, object]] = []
    for model_name, (pipeline, param_grid) in build_searches().items():
        print(f"Cross-validating {model_name}: 3 candidates x {CV_SPLITS} folds.", flush=True)
        search = GridSearchCV(
            estimator=pipeline,
            param_grid=param_grid,
            scoring=SCORING,
            refit=False,
            cv=cv,
            n_jobs=1,
            pre_dispatch=1,
            error_score="raise",
            return_train_score=False,
        )
        search.fit(X_train, y_train)
        cv_results = search.cv_results_
        best_index = int(np.argmax(cv_results["mean_test_average_precision"]))
        for index, parameters in enumerate(cv_results["params"]):
            results.append(
                {
                    "model": model_name,
                    "parameters": json.dumps(parameters, sort_keys=True),
                    "best_by_mean_average_precision": index == best_index,
                    "cv_mean_average_precision": float(cv_results["mean_test_average_precision"][index]),
                    "cv_std_average_precision": float(cv_results["std_test_average_precision"][index]),
                    "cv_mean_roc_auc": float(cv_results["mean_test_roc_auc"][index]),
                    "cv_std_roc_auc": float(cv_results["std_test_roc_auc"][index]),
                    "cv_mean_accuracy": float(cv_results["mean_test_accuracy"][index]),
                    "cv_mean_precision": float(cv_results["mean_test_precision"][index]),
                    "cv_mean_recall": float(cv_results["mean_test_recall"][index]),
                    "cv_mean_f1": float(cv_results["mean_test_f1"][index]),
                    "cv_mean_brier_score": float(-cv_results["mean_test_neg_brier_score"][index]),
                }
            )

    results_frame = pd.DataFrame(results).sort_values(
        ["model", "cv_mean_average_precision"],
        ascending=[True, False],
    )
    output_dir = project_root / "reports" / "model_selection" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "training_cv_results.csv"
    metadata_path = output_dir / "training_cv_metadata.json"
    results_frame.to_csv(results_path, index=False)

    metadata: dict[str, object] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": split_metadata["source_sha256"],
        "split_indices_sha256": split_metadata["split_indices_sha256"],
        "random_seed": DEFAULT_RANDOM_SEED,
        "split_random_seed": int(split_metadata["random_seed"]),
        "cv_strategy": "StratifiedKFold",
        "cv_splits": CV_SPLITS,
        "tuning_candidates_per_model": 3,
        "selection_metric": "average_precision",
        "reported_metrics": [
            "average_precision",
            "roc_auc",
            "accuracy",
            "precision",
            "recall",
            "f1",
            "brier_score",
        ],
        "train_row_count": int(len(train_indices)),
        "holdout_row_count": int(split_metadata["test_row_count"]),
        "holdout_used_for_model_selection": False,
        "model_artifacts_saved": False,
        "scikit_learn_version": sklearn.__version__,
        "lightgbm_version": lightgbm.__version__,
        "xgboost_version": xgboost.__version__,
        "results_file": results_path.name,
    }
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return results_frame, metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    results, metadata = run_training_cv(project_root)
    display_columns = [
        "model",
        "parameters",
        "cv_mean_average_precision",
        "cv_std_average_precision",
        "cv_mean_roc_auc",
        "cv_mean_f1",
        "cv_mean_brier_score",
    ]
    print(results.loc[:, display_columns].to_string(index=False))
    print(f"\nSaved training-only CV results under {project_root / 'reports' / 'model_selection' / 'v1'}")
    print(f"Holdout used for model selection: {metadata['holdout_used_for_model_selection']}")


if __name__ == "__main__":
    main()
