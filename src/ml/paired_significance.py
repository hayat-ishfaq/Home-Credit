"""Paired significance analysis for repeated-CV model comparisons."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.stats import t as student_t

from .research_benchmark import CV_REPEATS, CV_SPLITS, METRICS
from .splits import DEFAULT_RANDOM_SEED, sha256_file

REFERENCE_MODEL = "xgboost"
COMPARISON_MODELS = (
    "catboost",
    "lightgbm",
    "logistic_regression",
    "random_forest",
)


def corrected_resampled_t_test(
    differences: np.ndarray | pd.Series,
    *,
    n_splits: int,
    confidence_level: float = 0.95,
) -> dict[str, float | None]:
    """Calculate the Nadeau-Bengio corrected paired t-test and confidence interval."""
    values = np.asarray(differences, dtype=np.float64)
    if values.ndim != 1 or values.size < 2:
        raise ValueError("At least two paired fold differences are required.")
    if not np.isfinite(values).all():
        raise ValueError("Paired differences must be finite.")
    if n_splits < 2:
        raise ValueError("n_splits must be at least 2.")
    if not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be between 0 and 1.")

    count = int(values.size)
    mean_difference = float(np.mean(values))
    std_difference = float(np.std(values, ddof=1))
    correction_ratio = 1.0 / (n_splits - 1)
    corrected_se = float(
        std_difference * np.sqrt((1.0 / count) + correction_ratio)
    )
    degrees_freedom = count - 1
    if corrected_se == 0:
        statistic = 0.0 if mean_difference == 0 else None
        p_value = 1.0 if mean_difference == 0 else 0.0
        interval_low = interval_high = mean_difference
    else:
        statistic = mean_difference / corrected_se
        p_value = float(2 * student_t.sf(abs(statistic), df=degrees_freedom))
        critical_value = float(
            student_t.ppf((1 + confidence_level) / 2, df=degrees_freedom)
        )
        interval_low = mean_difference - critical_value * corrected_se
        interval_high = mean_difference + critical_value * corrected_se

    return {
        "mean_difference": mean_difference,
        "std_difference": std_difference,
        "corrected_standard_error": corrected_se,
        "t_statistic": None if statistic is None else float(statistic),
        "degrees_freedom": float(degrees_freedom),
        "p_value": p_value,
        "confidence_interval_low": float(interval_low),
        "confidence_interval_high": float(interval_high),
        "correction_ratio": correction_ratio,
    }


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Apply Holm-Bonferroni family-wise correction to named p-values."""
    if not p_values:
        return {}
    if any(not np.isfinite(value) or not 0 <= value <= 1 for value in p_values.values()):
        raise ValueError("P-values must be finite values between 0 and 1.")

    ordered = sorted(p_values.items(), key=lambda item: item[1])
    adjusted: dict[str, float] = {}
    running_max = 0.0
    count = len(ordered)
    for rank, (name, p_value) in enumerate(ordered):
        running_max = max(running_max, min(1.0, (count - rank) * p_value))
        adjusted[name] = running_max
    return adjusted


def analyze_paired_folds(
    fold_results: pd.DataFrame,
    *,
    n_splits: int = CV_SPLITS,
    n_repeats: int = CV_REPEATS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare XGBoost against each CL-020 model on identical CV folds."""
    required = {"model", "repeat", "fold", *METRICS.keys()}
    if not required.issubset(fold_results.columns):
        raise ValueError("Fold results are missing model, fold, or metric columns.")
    if n_splits < 2 or n_repeats < 1:
        raise ValueError("CV must contain at least two splits and one repeat.")
    if fold_results.duplicated(["model", "repeat", "fold"]).any():
        raise ValueError("Each model must have exactly one score per repeat/fold pair.")

    expected_models = {REFERENCE_MODEL, *COMPARISON_MODELS}
    if set(fold_results["model"]) != expected_models:
        raise ValueError("Fold results do not contain the expected CL-020 model set.")
    expected_fold_count = n_splits * n_repeats
    reference = fold_results.loc[fold_results["model"].eq(REFERENCE_MODEL)].sort_values(
        ["repeat", "fold"]
    )
    if len(reference) != expected_fold_count:
        raise ValueError("Reference model fold count does not match the CV protocol.")
    reference_keys = reference[["repeat", "fold"]].reset_index(drop=True)
    expected_keys = {
        (repeat, fold)
        for repeat in range(1, n_repeats + 1)
        for fold in range(1, n_splits + 1)
    }
    if set(map(tuple, reference_keys.to_numpy())) != expected_keys:
        raise ValueError("Reference model folds do not match the declared CV protocol.")

    pair_rows: list[dict[str, Any]] = []
    summary_rows: list[dict[str, Any]] = []
    for comparison_model in COMPARISON_MODELS:
        comparison = fold_results.loc[
            fold_results["model"].eq(comparison_model)
        ].sort_values(["repeat", "fold"])
        if len(comparison) != expected_fold_count:
            raise ValueError(f"{comparison_model} fold count does not match the protocol.")
        if not reference_keys.equals(comparison[["repeat", "fold"]].reset_index(drop=True)):
            raise ValueError(f"{comparison_model} folds are not paired with XGBoost.")

        summary: dict[str, Any] = {
            "reference_model": REFERENCE_MODEL,
            "comparison_model": comparison_model,
            "paired_fold_count": expected_fold_count,
        }
        for metric in METRICS:
            reference_values = reference[metric].to_numpy(dtype=np.float64)
            comparison_values = comparison[metric].to_numpy(dtype=np.float64)
            if not np.isfinite(reference_values).all() or not np.isfinite(
                comparison_values
            ).all():
                raise ValueError(f"Non-finite {metric} values cannot be compared.")
            differences = reference_values - comparison_values
            summary[f"{metric}_mean_difference"] = float(np.mean(differences))
            summary[f"{metric}_std_difference"] = float(np.std(differences, ddof=1))
            for index, difference in enumerate(differences):
                pair_rows.append(
                    {
                        "reference_model": REFERENCE_MODEL,
                        "comparison_model": comparison_model,
                        "repeat": int(reference.iloc[index]["repeat"]),
                        "fold": int(reference.iloc[index]["fold"]),
                        "metric": metric,
                        "reference_score": float(reference_values[index]),
                        "comparison_score": float(comparison_values[index]),
                        "difference_reference_minus_comparison": float(difference),
                    }
                )

        test = corrected_resampled_t_test(
            reference["pr_auc"].to_numpy() - comparison["pr_auc"].to_numpy(),
            n_splits=n_splits,
        )
        summary.update(
            {
                "primary_metric": "pr_auc",
                "primary_test": "Nadeau-Bengio corrected resampled t-test",
                "pr_auc_corrected_standard_error": test["corrected_standard_error"],
                "pr_auc_t_statistic": test["t_statistic"],
                "pr_auc_degrees_freedom": test["degrees_freedom"],
                "pr_auc_p_value": test["p_value"],
                "pr_auc_ci95_low": test["confidence_interval_low"],
                "pr_auc_ci95_high": test["confidence_interval_high"],
                "pr_auc_correction_ratio": test["correction_ratio"],
            }
        )
        summary_rows.append(summary)

    p_values = {
        row["comparison_model"]: row["pr_auc_p_value"]
        for row in summary_rows
    }
    adjusted = holm_adjust(p_values)
    for row in summary_rows:
        row["pr_auc_p_value_holm"] = adjusted[row["comparison_model"]]

    return pd.DataFrame(pair_rows), pd.DataFrame(summary_rows)


def run_paired_significance(project_root: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run corrected paired significance analysis on CL-020's saved CV folds."""
    reports_dir = project_root / "reports" / "model_selection" / "v1"
    data_path = project_root / "data" / "application_train.csv"
    split_indices_path = project_root / "reports" / "splits" / "v1" / "train_test_indices.npz"
    split_metadata_path = project_root / "reports" / "splits" / "v1" / "split_metadata.json"
    folds_path = reports_dir / "repeated_cv_folds.csv"
    cv_metadata_path = reports_dir / "repeated_cv_metadata.json"
    for path in (data_path, split_indices_path, split_metadata_path, folds_path, cv_metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required paired-test input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    cv_metadata = json.loads(cv_metadata_path.read_text(encoding="utf-8"))
    source_hash = sha256_file(data_path)
    split_hash = sha256_file(split_indices_path)
    if source_hash != split_metadata["source_sha256"] or source_hash != cv_metadata["source_sha256"]:
        raise ValueError("Saved split or CV results do not match application_train.csv.")
    if split_hash != split_metadata["split_indices_sha256"] or split_hash != cv_metadata[
        "split_indices_sha256"
    ]:
        raise ValueError("Saved CV results do not match the current train/holdout indices.")
    if cv_metadata["holdout_used_for_model_selection"] or cv_metadata[
        "holdout_used_for_evaluation"
    ]:
        raise ValueError("CL-020 CV metadata indicates holdout use.")
    if cv_metadata["application_test_used"]:
        raise ValueError("CL-020 metadata indicates application_test.csv was used.")
    if cv_metadata["cv_strategy"] != "RepeatedStratifiedKFold":
        raise ValueError("CL-020 folds do not use repeated stratified CV.")
    if int(cv_metadata["cv_splits"]) != CV_SPLITS or int(cv_metadata["cv_repeats"]) != CV_REPEATS:
        raise ValueError("CL-020 folds use different repeated-CV settings.")
    if int(cv_metadata["random_seed"]) != DEFAULT_RANDOM_SEED:
        raise ValueError("CL-020 folds use an unexpected random seed.")
    if int(cv_metadata["fold_count"]) != CV_SPLITS * CV_REPEATS:
        raise ValueError("CL-020 metadata reports an unexpected number of folds.")

    folds = pd.read_csv(folds_path)
    pair_differences, summary = analyze_paired_folds(
        folds,
        n_splits=int(cv_metadata["cv_splits"]),
        n_repeats=int(cv_metadata["cv_repeats"]),
    )
    output_dir = project_root / "reports" / "significance" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    differences_path = output_dir / "paired_fold_differences.csv"
    summary_path = output_dir / "paired_significance_summary.csv"
    metadata_path = output_dir / "paired_significance_metadata.json"
    pair_differences.to_csv(differences_path, index=False)
    summary.to_csv(summary_path, index=False)

    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": source_hash,
        "split_indices_sha256": split_hash,
        "input_fold_results": str(folds_path.relative_to(project_root)),
        "application_test_used": False,
        "holdout_used": False,
        "cv_strategy": cv_metadata["cv_strategy"],
        "cv_splits": int(cv_metadata["cv_splits"]),
        "cv_repeats": int(cv_metadata["cv_repeats"]),
        "paired_fold_count": int(cv_metadata["fold_count"]),
        "random_seed": int(cv_metadata["random_seed"]),
        "reference_model": REFERENCE_MODEL,
        "comparison_models": list(COMPARISON_MODELS),
        "primary_metric": "pr_auc",
        "primary_test": "Nadeau-Bengio corrected resampled t-test",
        "correction_ratio": 1.0 / (int(cv_metadata["cv_splits"]) - 1),
        "multiple_testing_correction": "Holm-Bonferroni across four PR-AUC comparisons",
        "other_metrics": "Paired fold differences are descriptive; no additional hypothesis tests.",
        "interpretation_note": (
            "Repeated-CV fold scores are dependent; corrected intervals and p-values "
            "are approximate, and six paired folds provide limited power. XGBoost "
            "was selected using these same folds, so comparisons are exploratory "
            "and do not correct for winner's curse."
        ),
        "scikit_learn_version": sklearn.__version__,
        "scipy_version": scipy.__version__,
        "fold_differences_file": differences_path.name,
        "summary_file": summary_path.name,
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return pair_differences, summary, metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    _, summary, metadata = run_paired_significance(project_root)
    print("Paired CL-020 model comparisons (XGBoost - comparator, PR-AUC):")
    print(
        summary[
            [
                "comparison_model",
                "pr_auc_mean_difference",
                "pr_auc_ci95_low",
                "pr_auc_ci95_high",
                "pr_auc_p_value",
                "pr_auc_p_value_holm",
            ]
        ].to_string(index=False)
    )
    print(
        f"\nSaved paired-fold analysis under "
        f"{project_root / 'reports' / 'significance' / 'v1'}"
    )
    print(f"Multiple-testing correction: {metadata['multiple_testing_correction']}")


if __name__ == "__main__":
    main()
