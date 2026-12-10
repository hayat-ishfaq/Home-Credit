"""Training-only SHAP, feature-rank stability, and permutation analysis."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import shap
import sklearn
from scipy.stats import spearmanr
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold

from .model_selection import build_searches, load_selected_parameters
from .preprocessing import prepare_features_target
from .splits import DEFAULT_RANDOM_SEED, sha256_file

CV_SPLITS = 3
RANDOM_SEEDS = (42, 43, 44)
SHAP_SAMPLE_SIZE = 1_000
PERMUTATION_TOP_FEATURES = 20
PERMUTATION_REPEATS = 2
GLOBAL_PLOT_FEATURES = 20
DEPENDENCE_PLOT_FEATURES = 3


def normalize_shap_values(
    values: Any,
    *,
    row_count: int,
    feature_count: int,
) -> np.ndarray:
    """Validate SHAP output and select the positive class for binary models."""
    array = np.asarray(values, dtype=np.float64)
    if array.ndim == 3:
        if array.shape[2] != 2:
            raise ValueError("SHAP returned an unsupported class dimension.")
        array = array[:, :, 1]
    if array.shape != (row_count, feature_count):
        raise ValueError("SHAP contributions do not match the sample feature schema.")
    if not np.isfinite(array).all():
        raise ValueError("SHAP returned non-finite contribution values.")
    return array


def _cleaned_to_input_features(input_features: list[str]) -> dict[str, str]:
    mapping = {feature: feature for feature in input_features}
    if "DAYS_BIRTH" in mapping:
        mapping["AGE_YEARS"] = "DAYS_BIRTH"
    if "DAYS_EMPLOYED" in mapping:
        mapping["EMPLOYED_YEARS"] = "DAYS_EMPLOYED"
        mapping["DAYS_EMPLOYED_ANOMALY"] = "DAYS_EMPLOYED"
    return mapping


def aggregate_shap_by_input_feature(
    values: np.ndarray,
    transformed_feature_names: list[str] | np.ndarray,
    input_features: list[str],
) -> tuple[np.ndarray, list[str]]:
    """Sum encoded-feature contributions back to the original application fields."""
    array = np.asarray(values, dtype=np.float64)
    names = [str(name) for name in transformed_feature_names]
    if array.ndim != 2 or array.shape[1] != len(names):
        raise ValueError("SHAP matrix width does not match transformed feature names.")
    if not np.isfinite(array).all():
        raise ValueError("SHAP contributions must be finite.")
    if len(set(input_features)) != len(input_features):
        raise ValueError("Input feature names must be unique.")

    cleaned_to_input = _cleaned_to_input_features(input_features)
    cleaned_names = sorted(cleaned_to_input, key=len, reverse=True)
    group_indices: dict[str, int] = {}
    grouped = np.zeros((array.shape[0], len(input_features)), dtype=np.float64)
    input_indices = {name: index for index, name in enumerate(input_features)}
    for column_index, transformed_name in enumerate(names):
        bare_name = transformed_name.split("__", maxsplit=1)[-1]
        if bare_name.startswith("missingindicator_"):
            bare_name = bare_name[len("missingindicator_") :]
        cleaned_name = next(
            (
                candidate
                for candidate in cleaned_names
                if bare_name == candidate or bare_name.startswith(candidate + "_")
            ),
            None,
        )
        if cleaned_name is None:
            raise ValueError(
                f"Cannot map transformed feature {transformed_name!r} to an input field."
            )
        input_name = cleaned_to_input[cleaned_name]
        target_index = input_indices[input_name]
        grouped[:, target_index] += array[:, column_index]
        group_indices[input_name] = target_index

    missing_features = set(input_features) - set(group_indices)
    if missing_features:
        raise ValueError(f"No transformed SHAP features found for: {sorted(missing_features)}")
    return grouped, input_features.copy()


def summarize_feature_ranks(run_importance: pd.DataFrame) -> pd.DataFrame:
    """Aggregate importance and top-k frequency across seed/fold runs."""
    required = {"seed", "fold", "feature", "mean_abs_shap", "rank"}
    if run_importance.empty or not required.issubset(run_importance.columns):
        raise ValueError("Run importance is empty or missing required columns.")
    if run_importance.duplicated(["seed", "fold", "feature"]).any():
        raise ValueError("Each input feature must have one rank per seed/fold run.")
    summary = (
        run_importance.groupby("feature", sort=False)
        .agg(
            mean_abs_shap=("mean_abs_shap", "mean"),
            mean_rank=("rank", "mean"),
            rank_std=("rank", lambda values: float(np.std(values, ddof=0))),
            run_count=("rank", "count"),
            top_10_frequency=("rank", lambda values: float(np.mean(values <= 10))),
            top_15_frequency=("rank", lambda values: float(np.mean(values <= 15))),
        )
        .reset_index()
    )
    return summary.sort_values(
        ["mean_abs_shap", "feature"],
        ascending=[False, True],
        ignore_index=True,
    )


def calculate_rank_stability(run_importance: pd.DataFrame) -> pd.DataFrame:
    """Compare complete feature rankings and top-k overlap for every run pair."""
    required = {"seed", "fold", "feature", "rank"}
    if run_importance.empty or not required.issubset(run_importance.columns):
        raise ValueError("Run importance is empty or missing rank identifiers.")

    rows: list[dict[str, Any]] = []
    runs = list(run_importance.groupby(["seed", "fold"], sort=True))
    for ((seed_a, fold_a), left_rows), ((seed_b, fold_b), right_rows) in combinations(
        runs,
        2,
    ):
        left = left_rows.set_index("feature")["rank"]
        right = right_rows.set_index("feature")["rank"]
        common = left.index.intersection(right.index)
        if len(common) < 2:
            raise ValueError("At least two common features are required for rank correlation.")
        rho = float(spearmanr(left.loc[common], right.loc[common]).statistic)
        top_10_a = set(left.nsmallest(10).index)
        top_10_b = set(right.nsmallest(10).index)
        top_15_a = set(left.nsmallest(15).index)
        top_15_b = set(right.nsmallest(15).index)
        rows.append(
            {
                "seed_a": int(seed_a),
                "fold_a": int(fold_a),
                "seed_b": int(seed_b),
                "fold_b": int(fold_b),
                "common_feature_count": int(len(common)),
                "spearman_rank_correlation": rho if np.isfinite(rho) else None,
                "top_10_overlap": len(top_10_a & top_10_b),
                "top_10_jaccard": len(top_10_a & top_10_b) / len(top_10_a | top_10_b),
                "top_15_overlap": len(top_15_a & top_15_b),
                "top_15_jaccard": len(top_15_a & top_15_b) / len(top_15_a | top_15_b),
            }
        )
    return pd.DataFrame(rows)


def _permutation_importance_for_run(
    pipeline: Any,
    X_sample: pd.DataFrame,
    y_sample: pd.Series,
    feature_importance: pd.DataFrame,
    *,
    seed: int,
    fold: int,
) -> list[dict[str, Any]]:
    """Estimate validation PR-AUC drop for the run's SHAP-leading raw inputs."""
    baseline = average_precision_score(
        y_sample,
        pipeline.predict_proba(X_sample)[:, 1],
    )
    candidates = feature_importance.nlargest(PERMUTATION_TOP_FEATURES, "mean_abs_shap")
    rows: list[dict[str, Any]] = []
    for feature_index, feature_row in enumerate(candidates.itertuples(index=False)):
        feature = str(feature_row.feature)
        original_values = X_sample[feature].to_numpy(copy=True)
        if pd.Series(original_values).nunique(dropna=False) <= 1:
            scores = [baseline] * PERMUTATION_REPEATS
        else:
            scores = []
            rng = np.random.default_rng(seed * 10_000 + fold * 100 + feature_index)
            for _ in range(PERMUTATION_REPEATS):
                permuted = X_sample.copy()
                permuted[feature] = rng.permutation(original_values)
                scores.append(
                    float(
                        average_precision_score(
                            y_sample,
                            pipeline.predict_proba(permuted)[:, 1],
                        )
                    )
                )
        rows.append(
            {
                "seed": seed,
                "fold": fold,
                "feature": feature,
                "baseline_average_precision": float(baseline),
                "permuted_average_precision_mean": float(np.mean(scores)),
                "average_precision_drop": float(baseline - np.mean(scores)),
                "permutation_repeats": PERMUTATION_REPEATS,
            }
        )
    return rows


def _summarize_permutation_importance(
    permutation_rows: pd.DataFrame,
    global_importance: pd.DataFrame,
) -> pd.DataFrame:
    summary = (
        permutation_rows.groupby("feature", sort=False)
        .agg(
            average_precision_drop_mean=("average_precision_drop", "mean"),
            average_precision_drop_std=(
                "average_precision_drop",
                lambda values: float(np.std(values, ddof=0)),
            ),
            permutation_run_count=("average_precision_drop", "count"),
        )
        .reset_index()
    )
    summary["permutation_mean_rank"] = summary["average_precision_drop_mean"].rank(
        method="min",
        ascending=False,
    )
    summary = summary.merge(
        global_importance[["feature", "mean_abs_shap", "mean_rank"]],
        on="feature",
        how="left",
        validate="one_to_one",
    )
    return summary.sort_values(
        "average_precision_drop_mean",
        ascending=False,
        ignore_index=True,
    )


def _plot_global_summary(
    grouped_values: np.ndarray,
    grouped_shap: np.ndarray,
    feature_names: list[str],
    importance: pd.DataFrame,
    path: Path,
) -> None:
    shown_features = importance.head(GLOBAL_PLOT_FEATURES)["feature"].tolist()
    feature_indices = {name: index for index, name in enumerate(feature_names)}
    rng = np.random.default_rng(DEFAULT_RANDOM_SEED)
    figure, axis = plt.subplots(figsize=(11, 9))
    color_mappable = None
    for row_index, feature in enumerate(shown_features):
        feature_index = feature_indices[feature]
        shap_values = grouped_shap[:, feature_index]
        raw_values = pd.Series(grouped_values[:, feature_index])
        numeric_values = pd.to_numeric(raw_values, errors="coerce")
        if numeric_values.notna().sum() > 0.9 * len(raw_values):
            colors = numeric_values.rank(pct=True).fillna(0.5).to_numpy()
        else:
            categories = raw_values.fillna("(missing)").astype(str)
            category_codes = categories.astype("category").cat.codes.to_numpy()
            colors = pd.Series(category_codes).rank(pct=True).to_numpy()
        jitter = rng.uniform(-0.28, 0.28, size=len(shap_values))
        scatter = axis.scatter(
            shap_values,
            row_index + jitter,
            c=colors,
            cmap="coolwarm",
            vmin=0,
            vmax=1,
            s=7,
            alpha=0.35,
            linewidths=0,
            rasterized=True,
        )
        color_mappable = scatter

    axis.axvline(0, color="black", linewidth=0.7, alpha=0.6)
    axis.set_yticks(range(len(shown_features)), shown_features)
    axis.invert_yaxis()
    axis.set_xlabel("Aggregated SHAP value (log-odds)")
    axis.set_title("Global SHAP summary across validation folds and seeds")
    axis.grid(axis="x", alpha=0.2)
    if color_mappable is not None:
        colorbar = figure.colorbar(color_mappable, ax=axis, pad=0.02)
        colorbar.set_label("Feature-value rank (low to high)")
    figure.tight_layout()
    figure.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def _plot_dependence(
    feature: str,
    raw_values: pd.Series,
    shap_values: np.ndarray,
    path: Path,
) -> None:
    figure, axis = plt.subplots(figsize=(9, 5))
    numeric_values = pd.to_numeric(raw_values, errors="coerce")
    if numeric_values.notna().sum() > 0.9 * len(raw_values):
        valid = numeric_values.notna().to_numpy() & np.isfinite(shap_values)
        axis.scatter(
            numeric_values.to_numpy()[valid],
            shap_values[valid],
            s=9,
            alpha=0.22,
            color="#2878B5",
            rasterized=True,
        )
        axis.set_xlabel(feature)
    else:
        categories = raw_values.fillna("(missing)").astype(str)
        top_categories = categories.value_counts().head(10).index
        display_values = categories.where(categories.isin(top_categories), "Other")
        category_order = display_values.value_counts().index.tolist()
        box_data = [
            shap_values[display_values.to_numpy() == category]
            for category in category_order
        ]
        axis.boxplot(box_data, tick_labels=category_order, showfliers=False)
        axis.tick_params(axis="x", labelrotation=35)
        axis.set_xlabel(f"{feature} category")
    axis.set_ylabel("Aggregated SHAP value (log-odds)")
    axis.set_title(f"SHAP dependence: {feature}")
    axis.grid(axis="y", alpha=0.2)
    figure.tight_layout()
    figure.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def _plot_permutation_comparison(importance: pd.DataFrame, path: Path) -> None:
    shown = importance.head(GLOBAL_PLOT_FEATURES)
    figure, axis = plt.subplots(figsize=(8, 7))
    axis.scatter(
        shown["mean_rank"],
        shown["permutation_mean_rank"],
        color="#2878B5",
        alpha=0.8,
    )
    for row in shown.itertuples(index=False):
        axis.annotate(str(row.feature), (row.mean_rank, row.permutation_mean_rank), fontsize=7)
    axis.set_xlabel("Mean SHAP rank (lower is more important)")
    axis.set_ylabel("Permutation rank by validation PR-AUC drop")
    axis.set_title("SHAP and permutation-importance ranking")
    axis.grid(alpha=0.2)
    figure.tight_layout()
    figure.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def run_shap_analysis(project_root: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run fold-local explanations and permutation comparisons on training rows."""
    data_path = project_root / "data" / "application_train.csv"
    split_dir = project_root / "reports" / "splits" / "v1"
    indices_path = split_dir / "train_test_indices.npz"
    split_metadata_path = split_dir / "split_metadata.json"
    model_selection_dir = project_root / "reports" / "model_selection" / "v1"
    cv_results_path = model_selection_dir / "training_cv_results.csv"
    cv_metadata_path = model_selection_dir / "training_cv_metadata.json"
    for path in (data_path, indices_path, split_metadata_path, cv_results_path, cv_metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required SHAP analysis input not found: {path}")

    split_metadata = json.loads(split_metadata_path.read_text(encoding="utf-8"))
    cv_metadata = json.loads(cv_metadata_path.read_text(encoding="utf-8"))
    source_hash = sha256_file(data_path)
    split_hash = sha256_file(indices_path)
    if source_hash != split_metadata["source_sha256"] or source_hash != cv_metadata["source_sha256"]:
        raise ValueError("Saved split or CV results do not match application_train.csv.")
    if split_hash != split_metadata["split_indices_sha256"] or split_hash != cv_metadata[
        "split_indices_sha256"
    ]:
        raise ValueError("Saved model-selection results do not match the saved train/holdout split.")
    if cv_metadata.get("holdout_used_for_model_selection") or cv_metadata.get(
        "application_test_used"
    ):
        raise ValueError("Model-selection metadata reports holdout or application_test use.")
    if int(cv_metadata["cv_splits"]) < 2:
        raise ValueError("Model-selection metadata reports an invalid CV split count.")

    frame = pd.read_csv(data_path)
    if len(frame) != int(split_metadata["row_count"]):
        raise ValueError("Training data row count does not match split metadata.")
    with np.load(indices_path) as saved_indices:
        train_indices = saved_indices["train_indices"]
    X_train, y_train = prepare_features_target(frame.iloc[train_indices])
    selected_parameters = load_selected_parameters("xgboost", cv_results_path)
    pipeline_template, _ = build_searches()["xgboost"]

    run_importance_rows: list[dict[str, Any]] = []
    grouped_shap_samples: list[np.ndarray] = []
    grouped_value_samples: list[np.ndarray] = []
    permutation_rows: list[dict[str, Any]] = []
    input_features = X_train.columns.tolist()
    run_count = len(RANDOM_SEEDS) * CV_SPLITS

    for seed in RANDOM_SEEDS:
        splitter = StratifiedKFold(n_splits=CV_SPLITS, shuffle=True, random_state=seed)
        for fold, (fit_indices, validation_indices) in enumerate(
            splitter.split(X_train, y_train),
            start=1,
        ):
            pipeline = pipeline_template.set_params(
                **selected_parameters,
                classifier__random_state=seed,
            )
            pipeline.fit(X_train.iloc[fit_indices], y_train.iloc[fit_indices])
            sample_size = min(SHAP_SAMPLE_SIZE, len(validation_indices))
            validation_frame = X_train.iloc[validation_indices]
            X_sample = validation_frame.sample(n=sample_size, random_state=seed + fold)
            y_sample = y_train.loc[X_sample.index]

            preprocessing = pipeline.named_steps["preprocessing"]
            cleaned = preprocessing.named_steps["application_cleaner"].transform(X_sample)
            transformed = preprocessing.named_steps["column_transformer"].transform(cleaned)
            if hasattr(transformed, "toarray"):
                transformed = transformed.toarray()
            transformed_names = preprocessing.named_steps[
                "column_transformer"
            ].get_feature_names_out()
            classifier = pipeline.named_steps["classifier"]
            shap_output = shap.TreeExplainer(classifier).shap_values(
                transformed,
                check_additivity=False,
            )
            shap_values = normalize_shap_values(
                shap_output,
                row_count=sample_size,
                feature_count=len(transformed_names),
            )
            grouped_shap, grouped_features = aggregate_shap_by_input_feature(
                shap_values,
                transformed_names,
                input_features,
            )
            mean_abs_shap = np.mean(np.abs(grouped_shap), axis=0)
            ranks = pd.Series(mean_abs_shap, index=grouped_features).rank(
                method="min",
                ascending=False,
            )
            run_importance = pd.DataFrame(
                {
                    "seed": seed,
                    "fold": fold,
                    "feature": grouped_features,
                    "mean_abs_shap": mean_abs_shap,
                    "rank": ranks.to_numpy(dtype=np.int64),
                }
            )
            run_importance_rows.extend(run_importance.to_dict(orient="records"))
            grouped_shap_samples.append(grouped_shap)
            grouped_value_samples.append(X_sample.loc[:, grouped_features].to_numpy())
            permutation_rows.extend(
                _permutation_importance_for_run(
                    pipeline,
                    X_sample,
                    y_sample,
                    run_importance,
                    seed=seed,
                    fold=fold,
                )
            )
            print(
                f"SHAP seed {seed}, fold {fold}: explained {sample_size} validation rows.",
                flush=True,
            )

    run_importance_frame = pd.DataFrame(run_importance_rows)
    global_importance = summarize_feature_ranks(run_importance_frame)
    rank_stability = calculate_rank_stability(run_importance_frame)
    permutation_frame = pd.DataFrame(permutation_rows)
    permutation_summary = _summarize_permutation_importance(
        permutation_frame,
        global_importance,
    )
    grouped_shap_all = np.concatenate(grouped_shap_samples, axis=0)
    grouped_values_all = np.concatenate(grouped_value_samples, axis=0)

    output_dir = project_root / "reports" / "explanations" / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    run_importance_path = output_dir / "shap_run_importance.csv"
    global_importance_path = output_dir / "shap_global_importance.csv"
    rank_stability_path = output_dir / "shap_rank_stability.csv"
    permutation_summary_path = output_dir / "shap_permutation_comparison.csv"
    run_importance_frame.to_csv(run_importance_path, index=False)
    global_importance.to_csv(global_importance_path, index=False)
    rank_stability.to_csv(rank_stability_path, index=False)
    permutation_summary.to_csv(permutation_summary_path, index=False)

    global_plot_path = output_dir / "shap_global_summary.png"
    _plot_global_summary(
        grouped_values_all,
        grouped_shap_all,
        input_features,
        global_importance,
        global_plot_path,
    )
    dependence_paths: list[str] = []
    for rank, feature in enumerate(
        global_importance.head(DEPENDENCE_PLOT_FEATURES)["feature"],
        start=1,
    ):
        feature_index = input_features.index(feature)
        path = output_dir / f"shap_dependence_{rank:02d}.png"
        _plot_dependence(
            feature,
            pd.Series(grouped_values_all[:, feature_index]),
            grouped_shap_all[:, feature_index],
            path,
        )
        dependence_paths.append(path.name)
    permutation_plot_path = output_dir / "shap_permutation_comparison.png"
    _plot_permutation_comparison(permutation_summary, permutation_plot_path)

    valid_correlations = rank_stability["spearman_rank_correlation"].dropna()
    metadata: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": data_path.name,
        "source_sha256": source_hash,
        "split_indices_sha256": split_hash,
        "training_row_count": int(len(X_train)),
        "holdout_used": False,
        "application_test_used": False,
        "model": "xgboost",
        "selected_parameters": selected_parameters,
        "random_seeds": list(RANDOM_SEEDS),
        "folds_per_seed": CV_SPLITS,
        "explanation_run_count": run_count,
        "validation_sample_size_per_run": SHAP_SAMPLE_SIZE,
        "validation_rows_explained_total": int(len(grouped_shap_all)),
        "shap_method": "TreeExplainer",
        "shap_output_scale": "raw margin (log-odds)",
        "feature_grouping": "Encoded and engineered SHAP values are summed to original application inputs.",
        "permutation_metric": "average precision",
        "permutation_validation_only": True,
        "permutation_candidates_per_run": PERMUTATION_TOP_FEATURES,
        "permutation_repeats": PERMUTATION_REPEATS,
        "mean_pairwise_spearman_rank_correlation": float(valid_correlations.mean()),
        "minimum_pairwise_spearman_rank_correlation": float(valid_correlations.min()),
        "rank_stability_pair_count": int(len(rank_stability)),
        "limitations": [
            "The explanation sample is capped per validation fold.",
            "Permutation importance is computed only for each run's SHAP top features.",
            "Importance ranks are associational explanations, not causal effects.",
        ],
        "scikit_learn_version": sklearn.__version__,
        "scipy_version": scipy.__version__,
        "shap_version": shap.__version__,
        "run_importance_file": run_importance_path.name,
        "global_importance_file": global_importance_path.name,
        "rank_stability_file": rank_stability_path.name,
        "permutation_comparison_file": permutation_summary_path.name,
        "global_summary_plot": global_plot_path.name,
        "dependence_plots": dependence_paths,
        "permutation_comparison_plot": permutation_plot_path.name,
    }
    metadata_path = output_dir / "shap_analysis_metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return global_importance, permutation_summary, metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[2]
    global_importance, permutation_summary, metadata = run_shap_analysis(project_root)
    print("Top global SHAP features:")
    print(global_importance.head(15).to_string(index=False))
    print("\nSHAP versus validation permutation importance:")
    print(permutation_summary.head(15).to_string(index=False))
    print(
        "\nMean pairwise rank correlation: "
        f"{metadata['mean_pairwise_spearman_rank_correlation']:.4f}"
    )
    print(f"Saved plots and reports under {project_root / 'reports' / 'explanations' / 'v1'}")


if __name__ == "__main__":
    main()
