# Leakage-Safe Re-evaluation and Thin-File Robustness for Home Credit Default Prediction

**Status:** Research draft populated from local, verified project artifacts.  
**Dataset:** Kaggle Home Credit Default Risk public application tables.  
**Target course/report:** Draft; final venue/template is not confirmed.

## Abstract

This study evaluates a reproducible credit-default prediction workflow on the
Home Credit application-train table. It separates model selection from a saved
holdout, compares logistic regression and gradient-boosted trees, calibrates
probability outputs, evaluates robustness to missing external credit features,
and performs descriptive fairness and explanation stability analyses. The
246,008-row training partition and 61,503-row holdout used the fixed split seed
42. On the holdout, calibrated XGBoost achieved ROC-AUC 0.7589 and average
precision 0.2512, compared with logistic regression's ROC-AUC 0.7505 and
average precision 0.2355. The thin-file model evaluated without three
`EXT_SOURCE` features achieved ROC-AUC 0.7035 and average precision 0.1840 after
calibration. A separate 14-field/13-field application-input experiment was
substantially weaker and is not presented as a deployable extension. These
results support the value of leakage-safe comparison and show that thin-file
performance varies substantially across feature availability.

## 1. Introduction

Credit-default prediction is a high-stakes decision-support problem with
imbalanced outcomes, probability calibration requirements, and the need for
explanation. This project reproduces the public Home Credit competition
workflow under a stricter leakage-safe protocol and evaluates more than one
variant of model and feature availability.

The project has five research questions:

1. How do a logistic-regression baseline and XGBoost perform on a fixed,
   untouched holdout after training-only model selection?
2. How much robustness is lost when three external-credit-score features are
   removed?
3. Does sigmoid calibration improve actionable probabilities and recall?
4. How stable are SHAP feature rankings across folds and seeds?
5. How do gender- and age-band metrics differ at the fixed 0.5 threshold?

The principal contribution is not a new classifier. It is a documented,
reproducible evaluation design that separates preprocessing and tuning from
holdout evaluation, tests external-feature robustness, and adds calibration,
significance, explanation, fairness, and platform artifacts.

## 2. Related Work

Yang et al. [1] proposed interpretable ensemble learning with SHAP for Home
Credit default prediction. Their approach is the base-paper starting point for
this study. Mahmudi et al. [2] compared gradient-boosting algorithms on a
balanced Home Credit task, while Qiu et al. [3] compared several machine-learning
credit-risk models. These studies establish precedent for tree ensembles,
imbalanced-data experimentation, and interpretable risk scoring.

This project does not claim that it replicates every detail of the base paper.
It preserves a transparent distinction between the base-paper replication
protocol and a leakage-safe evaluation protocol. The replication analysis
should not be used for model selection because its resampled test-set class
balance differs from the natural target distribution.

## 3. Data and Experimental Design

The source was `application_train.csv`, with SHA-256
`52e96b895b1112e1c853f670e58372719c8441c5ed1c57ac2f7fad559d784f5f`.
The training partition contained 246,008 rows and the untouched holdout contained
61,503 rows. The holdout target distribution was 56,538 negatives and 4,965
positives. The split and CV random seed was 42.

Preprocessing was fit inside training folds. The holdout was reserved until
final model evaluation. Three-fold stratified CV was used for candidate
selection. XGBoost was compared with logistic regression, LightGBM, CatBoost,
and random forest for the broader benchmark.

### 3.1 Model variants

- **Standard:** the full application-feature XGBoost pipeline.
- **Thin-file:** the standard pipeline without `EXT_SOURCE_1`,
  `EXT_SOURCE_2`, and `EXT_SOURCE_3`.
- **Compact application form:** separate 14-field and 13-field candidates
  trained for a candidate frontend form. These are not active API artifacts.

## 4. Results

### 4.1 Leakage-safe holdout benchmark

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC/AP | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic regression | 0.9196 | 0.6100 | 0.0123 | 0.0241 | 0.7505 | 0.2355 | 0.0682 |
| XGBoost (depth 5) | 0.9201 | 0.6818 | 0.0181 | 0.0353 | 0.7589 | 0.2512 | 0.0676 |

At threshold 0.5, logistic regression produced 61 true positives and 39 false
positives. XGBoost produced 90 true positives and 42 false positives. The
results indicate strong default-rate class imbalance: accuracy alone is not a
useful operating-point metric.

Relevant artifact:
[holdout metrics](../reports/model_selection/v1/holdout_metrics.json).

### 4.2 Imbalance handling

| Strategy | ROC-AUC mean | PR-AUC mean | KS mean | Brier mean |
|---|---:|---:|---:|---:|
| None | 0.7558 | 0.2386 | 0.3809 | 0.0680 |
| Class weighting | 0.7548 | 0.2383 | 0.3785 | 0.1892 |
| Undersampling | 0.7528 | 0.2340 | 0.3754 | 0.2020 |
| SMOTE | 0.7439 | 0.2231 | 0.3603 | 0.0689 |

No-resampling produced the strongest mean PR-AUC and ROC-AUC in this repeated
cross-validation summary. These comparisons do not establish an operating
threshold or real-world cost optimum.

Artifact:
[imbalance-handling summary](../reports/imbalance_handling/v1/imbalance_handling_summary.csv).

### 4.3 Paired significance

Using six paired folds and the Nadeau-Bengio corrected resampled t-test, XGBoost
had a significant PR-AUC advantage over logistic regression (Holm-corrected
p = 2.4434e-06) and random forest (Holm-corrected p = 9.3478e-06).

The comparison with LightGBM was significant after Holm correction
(p = 0.0210). The CatBoost comparison was not significant
(p = 0.1567). These tests are exploratory because the model family was selected
with the same fold evidence.

Artifact:
[paired significance summary](../reports/significance/v1/paired_significance_summary.csv).

### 4.4 Calibration

Sigmoid calibration maintained ROC-AUC and PR-AUC for both variants. It changed
the threshold-0.5 confusion matrices and recall:

| Variant | Uncalibrated recall | Calibrated recall | Brier before | Brier after |
|---|---:|---:|---:|---:|
| Standard | 0.0181 | 0.0558 | 0.0676 | 0.0682 |
| Thin-file | 0.0004 | 0.0131 | 0.0706 | 0.0710 |

Calibration improved recall at the fixed threshold but did not improve standard
or thin-file Brier score in this holdout.

Artifact:
[calibration metrics](../reports/calibration/v1/calibration_metrics.json).

### 4.5 Thin-file robustness

At threshold 0.5, the calibrated standard XGBoost pipeline produced:

- ROC-AUC: 0.7589
- PR-AUC: 0.2512
- Recall: 0.0558
- Precision: 0.4877

The calibrated thin-file pipeline, excluding three `EXT_SOURCE` features,
produced:

- ROC-AUC: 0.7035
- PR-AUC: 0.1840
- Recall: 0.0131
- Precision: 0.3736

This degradation should be interpreted in an incomplete-feature-availability
context rather than as a general estimate of real-world thin-file performance.

### 4.6 SHAP stability

Across nine training-fold comparisons (three seeds and three folds), Spearman
rank correlations for 120 features ranged from approximately 0.870 to 0.929.
Top-10 Jaccard overlap ranged from 0.500 to 0.818. Top-15 Jaccard overlap
ranged from 0.500 to 0.875. Rankings are therefore reasonably stable but not
identical across fits.

Artifact:
[SHAP rank stability](../reports/explanations/v1/shap_rank_stability.csv).

### 4.7 Fairness audit

The fixed-threshold descriptive audit found the following eligible-group gaps:

| Variant / attribute | Metric | Maximum minus minimum |
|---|---|---:|
| Standard / gender | Approval rate | 0.0075 |
| Standard / gender | TPR | 0.0257 |
| Standard / gender | FPR | 0.0040 |
| Standard / age | Approval rate | 0.0213 |
| Standard / age | TPR | 0.0780 |
| Standard / age | FPR | 0.0161 |
| Sensitive features removed / gender | Approval rate | 0.0045 |
| Sensitive features removed / gender | TPR | 0.0121 |
| Sensitive features removed / gender | FPR | 0.0021 |
| Sensitive features removed / age | Approval rate | 0.0343 |
| Sensitive features removed / age | TPR | 0.1214 |
| Sensitive features removed / age | FPR | 0.0227 |

The results are descriptive and do not establish legal compliance or a
causal explanation for group differences. The XNA gender group was excluded
from eligible gender-gap summaries because it was below the minimum size.

Artifact:
[fairness gap summary](../reports/fairness/v1/fairness_gap_summary.csv).

## 5. Compact Application-Form Experiment

Separate 14-field and 13-field XGBoost candidates were evaluated only as
research prototypes. The 14-field standard candidate achieved ROC-AUC 0.6910
and average precision 0.1752. The 13-field thin candidate achieved ROC-AUC
0.6765 and average precision 0.1625. Both are substantially below the full-input
calibrated models.

These candidates are not active API artifacts and are not fairness-audited
for this compact feature set. The age and gender columns are optional in the
candidate form, and no application result or risk band should be claimed before
integration and separate validation.

Artifact:
[compact-form holdout metrics](../reports/app_input_model/v1/app_input_holdout_metrics.json).

## 6. Figures

- Holdout and calibration plots:
  [calibration curves](../reports/calibration/v1/calibration_curves.png)
- SHAP global importance:
  [SHAP summary](../reports/explanations/v1/shap_global_summary.png)
- Fairness gap visualization:
  [fairness gap comparison](../reports/fairness/v1/fairness_gap_comparison.png)
- Threshold/cost analysis:
  [cost curves](../reports/threshold_analysis/v1/cost_curves.png)

## 7. Discussion

The full-input XGBoost model showed higher aggregate discrimination than
logistic regression on the fixed holdout, while both models retained very low
recall at threshold 0.5. This reflects the natural class imbalance and the
conservativeness of a fixed binary threshold. Paired fold tests support a
substantial XGBoost advantage over logistic regression, although the model
selection protocol makes the p-values exploratory rather than independent
confirmation.

Calibration increased recall at 0.5, but Brier score did not improve. The
thin-file variant remained discriminative but had lower PR-AUC and recall.
Therefore, thin-file results should trigger explicit feature-availability
reporting rather than be treated as equivalent to the standard model.

SHAP rankings were moderately stable across folds and seeds. Fairness gaps
were observable, especially in TPR and age-band metrics, but the fixed threshold
and public-dataset constraints limit causal and policy conclusions.

## 8. Limitations

1. The holdout is a single public-dataset split with seed 42.
2. Fold-level significance tests were used for model comparison and should not
   be interpreted as independent holdout evidence.
3. The 0.5 threshold is not a claimed lending operating point.
4. Cost ratios and threshold sweeps are illustrative and not real costs.
5. Compact form candidates are not deployed or fully fairness-audited.
6. Supplementary application tables were not used in the current application-only
   scope.
7. Gender and age are sensitive attributes and are not sufficient for a legal
   fairness determination.

## 9. Conclusion

Within the documented evaluation protocol, calibrated XGBoost outperformed
logistic regression on aggregate discrimination and remained usable for
thin-file comparison. It did not remove the low-recall and class-imbalance
constraints of threshold 0.5. Leakage-safe training/holdout separation,
calibration, SHAP stability, fairness summaries, and cost-threshold analysis
provide a more complete research case than a single accuracy value. Future work
should integrate an approved compact form only after separate fairness
validation, define a business or policy threshold, and complete multi-table
feature ablations.

## References

[1] S. Yang, Z. Huang, W. Xiao, and X. Shen, "Interpretable Credit Default
Prediction with Ensemble Learning and SHAP," arXiv:2505.20815, 2025.

[2] H. Mahmudi, R. Bhargava, and R. K. K. Das, "Evaluation of Gradient Boosting
Algorithms on Balanced Home Credit Default Risk," 2022 International Conference
on Trends in Quantum Computing and Emerging Business Technologies, 2022.

[3] Z. Qiu, Y. Li, P. Ni, and G. Li, "Credit Risk Scoring Analysis Based on
Machine Learning Models," 2019 6th International Conference on Information
Science and Control Engineering, 2019.
