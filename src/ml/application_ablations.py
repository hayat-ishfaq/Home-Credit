"""Evaluate application-only feature sets and compact fairness on the frozen holdout."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import joblib
import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text

from .calibration import fit_calibrated_classifier
from .fairness_audit import build_sensitive_groups, calculate_group_metrics, summarize_fairness_gaps
from .model_artifacts import verify_checksum_manifest
from .model_evaluation import evaluate_probabilities
from .model_selection import build_searches
from .preprocessing import prepare_features_target
from .splits import sha256_file


def plot_results(metrics, destination):
    labels = ["Full", "Full, no external scores", "Compact", "Compact, no external score",
              "One-feature rule", "Full, no EXT_SOURCE_3"]
    frame = pd.DataFrame.from_dict(metrics, orient="index")
    figure, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, key, title in zip(axes, ["roc_auc", "pr_auc_average_precision"],
                              ["ROC AUC", "Average precision"]):
        bars = ax.barh(labels, frame[key], color="#245980")
        ax.bar_label(bars, fmt="%.3f", padding=3)
        ax.set_xlim(0, 1 if key == "roc_auc" else 0.32)
        ax.set_title(title)
    axes[0].invert_yaxis()
    figure.suptitle("Application-only models on the same 61,503 holdout rows")
    figure.tight_layout()
    figure.savefig(destination, dpi=160)
    plt.close(figure)


def main():
    root = Path(__file__).resolve().parents[2]
    split = root / "reports/splits/v1"
    data = root / "data/application_train.csv"
    indices = split / "train_test_indices.npz"
    meta = json.loads((split / "split_metadata.json").read_text())
    for path, key in [(data, "source_sha256"), (indices, "split_indices_sha256")]:
        if sha256_file(path) != meta[key]:
            raise ValueError(f"Unexpected checksum for {path.name}")
    x, y = prepare_features_target(pd.read_csv(data))
    with np.load(indices) as saved:
        train, holdout = saved["train_indices"], saved["test_indices"]
    train_x, test_x = x.iloc[train], x.iloc[holdout]
    train_y, test_y = y.iloc[train], y.iloc[holdout]
    output = root / "reports/application_ablations/v1"
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    groups = []
    for family, directory in [("full", "models/v1"), ("compact", "models/app_input/v1")]:
        folder = root / directory
        manifest = json.loads((folder / "metadata.json").read_text())
        for key in ("source_sha256", "split_indices_sha256"):
            if manifest[key] != meta[key]:
                raise ValueError(f"{family}: {key} mismatch")
        for variant, spec in manifest["variants"].items():
            path = folder / spec["artifact_file"]
            if verify_checksum_manifest(path, folder / "checksums.sha256") != spec["sha256"]:
                raise ValueError(f"Unexpected artifact for {variant}")
            features = spec["input_features"]
            scores = joblib.load(path).predict_proba(test_x[features])[:, 1]
            results[f"{family}_{variant}"] = evaluate_probabilities(test_y, scores)
            if family == "compact":
                for attribute, values in build_sensitive_groups(test_x).items():
                    groups.append(calculate_group_metrics(test_y, scores, values,
                        model_variant=variant, sensitive_attribute=attribute, threshold=0.5))
    audit = pd.concat(groups, ignore_index=True)
    audit.to_csv(output / "compact_group_rates.csv", index=False)
    summarize_fairness_gaps(audit).drop(columns="gap_without_minus_with").to_csv(output / "compact_group_gaps.csv", index=False)
    ranking = pd.read_csv(root / "reports/explanations/v1/shap_permutation_comparison.csv")
    feature = ranking.loc[ranking.average_precision_drop_mean.idxmax(), "feature"]
    median = train_x[feature].median()
    stump = DecisionTreeClassifier(max_depth=1, random_state=42)
    stump.fit(train_x[[feature]].fillna(median), train_y)
    results["top_feature_rule"] = evaluate_probabilities(test_y,
        stump.predict_proba(test_x[[feature]].fillna(median))[:, 1])
    full = json.loads((root / "models/v1/metadata.json").read_text())
    estimator, _ = build_searches()["xgboost"]
    estimator.set_params(**full["variants"]["standard"]["selected_parameters"])
    model = fit_calibrated_classifier(estimator, train_x.drop(columns=feature), train_y, 42)
    results["full_without_top_feature"] = evaluate_probabilities(test_y,
        model.predict_proba(test_x.drop(columns=feature))[:, 1])
    report = {"source_sha256":meta["source_sha256"], "split_indices_sha256":meta["split_indices_sha256"],
              "training_rows":len(train), "holdout_rows":len(holdout), "feature":feature,
              "selection":"Maximum mean training-fold permutation average-precision loss",
              "rule":export_text(stump, feature_names=[feature], decimals=6, show_weights=True),
              "rule_missing_imputation":median, "metrics":results}
    plot_results(results, output / "holdout_comparison.png")
    (output / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
