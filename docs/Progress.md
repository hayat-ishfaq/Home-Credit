# CreditLens: Project Progress

Track overall development of the Home Credit default-risk lab, research paper and CreditLens web app.

**Owner:** Hayat (Student ID 231994), Air University, Islamabad (FCAI)  
<<<<<<< HEAD
**Last updated:** 7 December 2026  
**Current phase:** E1 Modeling (Lab Core); CL-004 literature verification pending  
**Overall completion:** 25 of 72 items (35%)
=======
**Last updated:** 10 December 2026  
**Current phase:** Modeling and literature foundation complete; supplementary data decisions and research experiments pending  
**Overall completion:** 23 of 72 items (32%)
>>>>>>> 6e133a9 (Add cost-based threshold analysis for calibrated XGBoost variants)

---

## How to use this file

- Tick a box (`- [x]`) when the item meets its definition of done in the Feature Ticket List.
- Update the progress table and the date at the top after each work session.
- Record every important decision, blocker and weekly summary below, so the paper's method section can be written from facts.
- Priority tags: **P0** needed for lab and first draft, **P1** platform core and main research, **P2** enhancement. Size: **S** under half a day, **M** about one day, **L** two days or more.

## Progress summary

| Area | Done | Total | % | Status |
|---|---|---|---|---|
| Phase 0: Planning and documents | 12 | 14 | 86% | In progress |
| E0: Setup and Data | 2 | 5 | 40% | In progress |
| E1: Modeling (Lab Core) | 9 | 9 | 100% | Complete |
| E2: Research Experiments | 0 | 8 | 0% | Not started |
| E3: Backend and API | 3 | 10 | 30% | In progress |
| E4: Frontend | 0 | 11 | 0% | Not started |
| E5: Security and Access | 0 | 6 | 0% | Not started |
| E6: DevOps and Quality | 0 | 5 | 0% | Not started |
| E7: Research Paper | 0 | 4 | 0% | Not started |
<<<<<<< HEAD
| **Total** | **25** | **72** | **35%** | |

## Next actions

1. CL-004: complete the P0 literature validation; Google Scholar verification remains unresolved.
2. CL-020: begin leakage-safe benchmark experiments for the research extension.
3. CL-027: define the final 10 to 15 application-form inputs after CL-025 dependencies.
=======
| **Total** | **23** | **72** | **32%** | |

## Next actions

1. CL-005: decide whether to add the supplementary-table aggregation before starting platform work.
2. CL-020: plan the first repeated benchmark experiment after the P0/P1 modeling foundation is stable.
3. CL-030: begin the FastAPI service after the research-experiment scope is fixed.
>>>>>>> 6e133a9 (Add cost-based threshold analysis for calibrated XGBoost variants)

## Checklists

### Phase 0: Planning and documents

- [x] Select base paper (Yang et al., 2025, arXiv:2505.20815) and read it in full
- [x] Verify the base paper uses the Kaggle Home Credit Default Risk dataset
- [x] Critical analysis of the base paper and list of research gaps
- [x] Draft research paper structure (title, abstract, sections, tables with placeholders)
- [x] Critical Review & Proposed Extension document
- [x] Product Requirements Document (PRD)
- [x] Technical Architecture Document
- [x] Security & Access Document
- [x] Frontend Specification
- [x] Feature Ticket List
- [x] Progress.md created
- [ ] Confirm the real deadlines for the lab submission and the paper draft
- [ ] Confirm the two lab models and write the justification in own words
- [x] Decide whether gender and age appear as app inputs (sensitive attributes): include both

### E0: Setup and Data

- [ ] **CL-001** Create GitHub repository and folder structure (P0, S)
- [x] **CL-002** Download Kaggle data and write the data dictionary (P0, S)
- [x] **CL-003** Exploratory data analysis notebook (P0, M)
- [x] **CL-004** Validate the dataset through research papers (P0, S)
- [ ] **CL-005** Aggregate supplementary tables to applicant level (P1, L)

### E1: Modeling (Lab Core)

- [x] **CL-010** Build leakage-safe preprocessing pipeline (P0, M)
- [x] **CL-011** Create the stratified 80/20 split (P0, S)
- [x] **CL-012** Train and evaluate logistic regression baseline (P0, M)
- [x] **CL-013** Train and evaluate LightGBM or XGBoost (P0, M)
- [x] **CL-014** Compare models and justify the choice (P0, S)
- [x] **CL-015** Save the best pipeline as .pkl with metadata (P0, S)
- [x] **CL-016** Train the thin-file variant without EXT_SOURCE (P0, M)
- [x] **CL-017** Calibrate probabilities (P1, M)
- [x] **CL-018** Cost-based threshold analysis (P1, M)

### E2: Research Experiments

- [ ] **CL-020** Leakage-safe benchmark of extended models (P1, L)
- [ ] **CL-021** Replicate the base paper setup (P1, M)
- [ ] **CL-022** Imbalance handling comparison (P2, M)
- [ ] **CL-023** Feature-set and external-score ablation (P1, L)
- [ ] **CL-024** Significance tests (P1, M)
- [ ] **CL-025** SHAP global, dependence and stability analysis (P1, L)
- [ ] **CL-026** Fairness audit (P1, M)
- [ ] **CL-027** Select the 10 to 15 app inputs (P0, S)

### E3: Backend and API

- [x] **CL-030** FastAPI skeleton and health endpoint (P0, S)
- [x] **CL-031** Model loader with checksum verification (P0, M)
- [x] **CL-032** POST /score with schema validation (P0, M)
- [ ] **CL-033** Reason codes from SHAP (P0, M)
- [ ] **CL-034** Thin-file mode and /score/compare (P0, S)
- [ ] **CL-035** Batch endpoint (P1, M)
- [ ] **CL-036** Database schema and migrations (P1, M)
- [ ] **CL-037** History endpoints (P1, M)
- [ ] **CL-038** Settings endpoint for cost and threshold (P1, S)
- [ ] **CL-039** Model information and fairness endpoints (P2, M)

### E4: Frontend

- [ ] **CL-040** Next.js project, layout and design tokens (P0, M)
- [ ] **CL-041** Score Applicant form with validation (P0, M)
- [ ] **CL-042** Result panel (P0, M)
- [ ] **CL-043** Thin-file switch and compare view (P0, M)
- [ ] **CL-044** Batch upload screen (P1, M)
- [ ] **CL-045** History list and detail (P1, M)
- [ ] **CL-046** Cost and threshold screen (P1, M)
- [ ] **CL-047** Model information page (P2, S)
- [ ] **CL-048** Fairness dashboard (P2, M)
- [ ] **CL-049** Dashboard home (P2, S)
- [ ] **CL-050** Admin screens (P2, M)

### E5: Security and Access

- [ ] **CL-060** Authentication (P1, M)
- [ ] **CL-061** Role-based access control (P1, M)
- [ ] **CL-062** API keys and rate limiting (P2, M)
- [ ] **CL-063** Upload limits and CSV sanitization (P1, S)
- [ ] **CL-064** Audit logging (P2, S)
- [ ] **CL-065** Secrets and repository hygiene (P0, S)

### E6: DevOps and Quality

- [ ] **CL-070** Dockerfiles and Docker Compose (P1, M)
- [ ] **CL-071** Deploy the demo (P1, M)
- [ ] **CL-072** Automated tests (P1, M)
- [ ] **CL-073** README, requirements and screenshots (P0, S)
- [ ] **CL-074** End-to-end demo script (P2, S)

### E7: Research Paper

- [ ] **CL-080** Fill the draft with real tables and figures (P0, L)
- [ ] **CL-081** Related work and reference check (P0, M)
- [ ] **CL-082** Discussion, limitations and conclusion (P1, M)
- [ ] **CL-083** Final proofread and originality check (P1, S)

## Decisions log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-07 | Base paper is Yang et al. 2025 (Home Credit, SMOTE, 11 models, SHAP) | Same dataset as the lab; clear, fixable weaknesses |
| 2026-12-07 | Focus on three contributions: leakage-safe re-evaluation, thin-file robustness, explanation stability and fairness; plus calibration and cost thresholds | Focused, defensible, finishable |
| 2026-12-07 | Product is CreditLens, an analyst web app on a documented API (FastAPI backend, Next.js frontend, PostgreSQL) | Meets lab needs and can grow into a platform |
| 2026-12-07 | Initial lab model proposal: logistic regression and LightGBM or XGBoost | Interpretable baseline plus best performer in the base paper |
| 2026-12-07 | Wider model comparison lives in a separate research notebook | Lab allows two models |
| 2026-12-07 | Keep logistic regression as the baseline; compare both boosters before choosing | User asked to select the booster based on results; user will write the model justification |
| 2026-12-07 | Select logistic regression and XGBoost for the lab comparison | User selected XGBoost after reviewing training-CV and holdout evidence; XGBoost scored ROC-AUC 0.75892 and average precision 0.25122 on the single holdout split |
| 2026-12-07 | Gender and age are planned as applicant-form inputs | User decision; document sensitive-attribute limitations and fairness use |
| 2026-12-07 | Next.js selected; hosting, deadlines and paper format remain undecided | User decisions |
| 2026-12-07 | Defer CL-027 until after P1 work, including its CL-025 dependency | User selected this sequencing to honor the P0-before-P1 rule |
| 2026-12-07 | Local CL-001 scaffold created; GitHub publishing paused | User has not created a remote and asked to pause publishing |

## Open questions

- [ ] Real deadlines for the lab submission and the paper draft?
- [ ] Hosting choice for the demo (Render, Railway, other)?
- [ ] Target venue or template for the paper (course report, IEEE format, other)?
- [ ] Resume GitHub publishing and choose a remote URL and visibility.
- [ ] Review/redact personal identifiers in planning documents before any GitHub push.

## CL-004 Literature check (complete)

- Identified three scholarly works using the Home Credit data; citations are in the README and `paper/references.bib`.
- Checked titles and publication metadata against Crossref/OpenAlex and checked dataset references in available abstracts, including arXiv.
- Crossref confirms the 2019 Qiu, Li, Ni and Li proceedings record and the 2022 Mahmudi, Bhargava and Das proceedings record.
- arXiv confirms the 2025 Yang, Huang, Xiao and Shen preprint and identifies the Home Credit dataset; the arXiv record links it to IEEE DOI `10.1109/ICAHN67688.2025.00027`.
- Direct Google Scholar search could not be completed because the site required request verification. This does not invalidate the Crossref, OpenAlex and arXiv bibliographic checks, but a final paper submission should still have a manually reviewed Google Scholar citation index if required by the course.
- No paper draft is present yet; add these citations when the draft is available. These publications do not verify the local dataset's row or column counts.

## CL-002 Dataset intake (complete)

- `application_train.csv`: 307,511 rows, 122 columns, including `TARGET`; no malformed rows or duplicate `SK_ID_CURR` values.
- `TARGET` counts: 282,686 non-default labels (0) and 24,825 payment-difficulty labels (1), an 8.07% positive rate.
- `DAYS_EMPLOYED=365243` occurs 55,374 times; preserve as the known sentinel anomaly for preprocessing.
- `application_test.csv`: 48,744 rows, 121 columns, no `TARGET`; retained only as the competition test split, not for training or validation.
- All 122 training-table columns are documented in `docs/data_dictionary.csv`, with observed dtype and missingness. Descriptions are paraphrased from the Home Credit column-description file; the source revision is linked in README.

## CL-003 Exploratory data analysis (complete)

- Notebook: `notebooks/01_application_eda.ipynb`; all analysis uses `application_train.csv` only and does not fit preprocessing or models.
- Target: 282,686 class-0 rows (91.93%) and 24,825 class-1 rows (8.07%); 67 of 122 columns contain missing values.
- `DAYS_EMPLOYED=365243` appears in 55,374 rows (18.01%); the notebook flags it for missing-value handling plus an indicator in the later pipeline.
- Categorical levels, selected amount/age/employment distributions, and descriptive target rates by gender and age band are summarized. Group rates are explicitly not treated as fairness or causal conclusions.
- Aggregated CSV summaries and four figures are saved under `reports/eda/`; no applicant-level rows are exported.
- Notebook code cells were executed sequentially with the project Python environment and all expected outputs verified. The VS Code notebook runner was unavailable in this session, so outputs are saved separately rather than embedded in the notebook.

## CL-010/CL-011 Modeling foundation (complete)

- Added a reusable scikit-learn preprocessing pipeline. It excludes `TARGET` and `SK_ID_CURR`, converts day counts to age/employment years, maps the `DAYS_EMPLOYED=365243` sentinel to missing plus an anomaly indicator, maps categorical `XNA` to missing, imputes/scales numeric features, and imputes/one-hot encodes categorical features.
- Transformations with learned state (imputation, scaling and category vocabulary) are fit only on training rows. The saved split uses seed 42, stratifies on `TARGET`, and contains positional row indices only.
- Saved 246,008 training indices and 61,503 holdout indices to `reports/splits/v1/train_test_indices.npz`. Metadata includes the source-file hash, split hash, seed, versions, counts and class rates; the holdout positive rate is 8.0728%, matching the full data rate (8.0729%).
- Verified the preprocessor on the actual split: fit on training rows, transformed holdout rows, and produced finite 305-feature matrices with identical shapes. The holdout was not used to fit preprocessing.
- Eight focused unit tests pass, including deterministic stratification, index persistence, sentinel handling, unknown categories and a check that holdout values do not change fitted imputation statistics or category vocabulary.
- Added pinned Python dependencies and setup/test commands to README. The first dependency install ran out of disk space; after space was reclaimed, all pinned dependencies installed, `pip check` passed and all tests passed. About 1.7 GB is currently free; recheck before installs or large outputs.

## CL-012/CL-013 model-selection evidence (training CV)

- Added equal-budget grid searches for logistic regression, LightGBM and XGBoost: three candidate settings per model, identical 3-fold stratified CV splits, seed 42, preprocessing fitted inside each fold, and average precision as the selection metric.
- CV used only the 246,008 saved training rows. The saved 61,503-row holdout was not passed to tuning or scoring. The CV stage saved no model artifacts; final holdout metrics are recorded below.
- Best CV candidate per model from `reports/model_selection/v1/training_cv_results.csv`:
  - Logistic regression (`C=0.1`): average precision 0.22457 (SD 0.00385); ROC-AUC 0.74762.
  - LightGBM (`num_leaves=15`): average precision 0.23638 (SD 0.00358); ROC-AUC 0.75446.
  - XGBoost (`max_depth=5`): average precision 0.23855 (SD 0.00339); ROC-AUC 0.75580.
- XGBoost's CV average precision is 0.00218 above LightGBM's; this small difference is within the observed fold-to-fold variation and has not been significance-tested. The user selected XGBoost as the lab's second model after reviewing the CV and holdout evidence; this single CV run does not establish a statistically significant difference.
- At the default 0.5 threshold, CV recall/F1 are low for all candidates; the roughly 91.9% accuracy is not a suitable selection basis for this imbalanced target. Threshold analysis is tracked separately.
- The candidate comparison is a single 3-fold CV run, not the repeated-CV experiment planned for research. The user selected XGBoost as the second lab model before the holdout was used for final comparison.

## CL-012/CL-013 final holdout evaluation (complete)

- The user selected XGBoost after reviewing the training-only CV candidates. Logistic regression and XGBoost were then fit on the saved training indices using the CV-selected settings and evaluated once on the untouched 20% holdout.
- Final aggregate metrics at the default 0.5 threshold are saved in `reports/model_selection/v1/holdout_metrics.csv` and `holdout_metrics.json`. The confusion-matrix row/column order is `[0, 1]`.
- Logistic regression: accuracy 0.91963, precision 0.61000, recall 0.01229, F1 0.02409, ROC-AUC 0.75049, average precision (PR-AUC summary) 0.23553, Brier 0.06821, KS 0.37019; confusion matrix `[[56499, 39], [4904, 61]]`.
- XGBoost: accuracy 0.92005, precision 0.68182, recall 0.01813, F1 0.03531, ROC-AUC 0.75892, average precision (PR-AUC summary) 0.25122, Brier 0.06755, KS 0.38570; confusion matrix `[[56496, 42], [4875, 90]]`.
- XGBoost is higher on the reported holdout metrics in this single split, but this is not a significance test and does not establish performance on other samples. Threshold 0.5 has very low recall for both models; cost/threshold analysis remains separate.
- The comparison metrics and user-authored model notes are recorded in CL-014 below. Standard and thin-file artifacts are recorded in CL-015/CL-016 below.

## CL-014 Model comparison (complete)

- Comparison table: `reports/model_selection/v1/holdout_metrics.csv`; detailed metrics and confusion matrices are in the adjacent JSON.
- The user selected XGBoost as the better-performing model based on the observed results and described logistic regression as "a simple baseline to compare against XGBoost."
- User's selection note: "as it is giving more accurate results." Accuracy alone should not be used as evidence because the target is imbalanced; the holdout ROC-AUC, average precision, recall and confusion matrices are also recorded above.

## CL-015/CL-016 Model artifacts and thin-file comparison (complete)

- Saved `models/v1/standard.pkl` (XGBoost using all 120 application predictors) and `models/v1/thin_file.pkl` (XGBoost without `EXT_SOURCE_1`, `EXT_SOURCE_2`, or `EXT_SOURCE_3`).
- `models/v1/metadata.json` records both variants, training features, CV-selected parameters, metrics, seeds, dataset/split hashes and library versions. `models/v1/checksums.sha256` verifies both artifact files.
- Re-running the standard-artifact save step preserves and re-verifies an existing thin-file variant when its data/split provenance matches; focused tests cover preservation and tamper detection.
- Both artifacts were reloaded and reproduced their fixed-input probabilities exactly within 1e-12 tolerance. The standard and thin-file checksums were independently reverified.
- Thin-file tuning used the same three XGBoost candidate depths and 3-fold CV budget, only on the saved training partition. Its selected configuration was `max_depth=7` (training CV average precision 0.17697, SD 0.00196; ROC-AUC 0.69574).
- On the same holdout, standard XGBoost scored ROC-AUC 0.75892 and average precision 0.25122; thin-file scored ROC-AUC 0.70352 and average precision 0.18401. At threshold 0.5, standard recall/F1 were 0.01813/0.03531 versus 0.00040/0.00080 for thin-file. Confusion matrices are saved in the metric JSON/CSV outputs.
- These are single-split results; the loss without external scores is observed on this split and is not a significance-tested generalization claim. CL-017 and CL-018 calibration and threshold evidence is recorded below.

## CL-017 Probability calibration (complete)

- Applied 3-fold stratified sigmoid calibration to both calibrated XGBoost artifacts using 246,008 training rows only. The untouched 61,503-row holdout was used once for evaluation.
- Standard XGBoost Brier score changed from 0.0675529 uncalibrated to 0.0682214 calibrated. Thin-file changed from 0.0705906 to 0.0710479.
- Calibration curves and metrics are saved under `reports/calibration/v1/`; calibrated artifacts and SHA-256 checksums were reloaded and verified.
- ROC-AUC and average precision are unchanged because calibration transforms probability values, not ranking.

## CL-018 Cost-based threshold analysis (complete)

- Evaluated both calibrated variants at threshold 0.5 and with an observed-score minimum-cost threshold using FN cost 5 and FP cost 1.
- Standard XGBoost: threshold 0.5 cost 23,731 (0.385851/applicant); minimum-cost threshold 0.133520 cost 20,623 (0.335317/applicant), recall 0.362538 and F1 0.311338.
- Thin-file XGBoost: threshold 0.5 cost 24,609 (0.400127/applicant); minimum-cost threshold 0.151610 cost 22,646 (0.368210/applicant), recall 0.235045 and F1 0.238455.
- Results are aggregate holdout-only evidence and are saved under `reports/thresholds/v1/`; the selected costs are configurable assumptions, not real-world lending costs.

## CL-017 Probability calibration (complete)

- Applied Platt/sigmoid calibration to both calibrated XGBoost variants using 3-fold stratified cross-validation only on the 246,008-row training partition.
- Calibration used `ensemble=False`, so each variant retains one full-training base estimator plus its fitted sigmoid calibrator.
- The untouched 61,503-row holdout was used only for one final aggregate calibration evaluation.
- Standard XGBoost holdout Brier score changed from 0.06755 before calibration to 0.06822 after calibration at threshold 0.5.
- Thin-file holdout Brier score changed from 0.07059 before calibration to 0.07105 after calibration at threshold 0.5.
- ROC-AUC and average precision were unchanged by calibration. At threshold 0.5, standard recall increased from 0.01813 to 0.05579; thin-file recall increased from 0.00040 to 0.01309.
- Calibration made these probabilities sigmoid-adjusted on this held-out sample, but the observed Brier scores did not improve; the result is not treated as evidence of better calibration beyond this split.
- Calibrated artifacts, metadata, checksums, calibration curves and reload verification are under `models/v1/` and `reports/calibration/v1/`.

## CL-018 Cost-based threshold analysis (complete)

- Swept calibrated standard and thin-file probabilities over 99 thresholds from 0.01 to 0.99 on the untouched holdout.
- Added three illustrative cost profiles: equal false-positive/false-negative cost, false-negative cost 5x false-positive cost, and false-negative cost 10x false-positive cost.
- Minimum-cost holdout thresholds:
  - Standard: equal cost 0.72, FN 5x 0.13, FN 10x 0.07.
  - Thin-file: equal cost 0.85, FN 5x 0.14, FN 10x 0.08.
- These costs are unit-cost assumptions for sensitivity analysis, not real applicant-review or default-loss estimates. The threshold with the actual cost ratio must be chosen only after the responsible analyst confirms the real cost inputs.
- Outputs are saved under `reports/threshold_analysis/v1/`, including the full aggregate sweep and cost curves.

## Risks and blockers

| Risk | Status | Mitigation |
|---|---|---|
| Multi-table feature engineering takes longer than planned | Open | Ship application-table models first; add tables step by step |
| Model files too large for GitHub or the demo host | Open | Compact models, top-feature inputs, Git LFS or download link |
| Thin-file model performs poorly | Open | Report it honestly as a finding |
| Scope grows beyond the time available | Open | Follow priorities P0, then P1, then P2 |
| Unsafe loading of .pkl files | Mitigated by design | Checksums, project-built files only |
| Local C: drive space | Mitigated for current work | About 1.7 GB is free; recheck before installs or large outputs |

## Results log (fill in as experiments finish)

| Date | Experiment | Key result | Where saved |
|---|---|---|---|
| 2026-12-07 | Preliminary training-only model CV | Best AP: logistic 0.22457 ± 0.00385; LightGBM 0.23638 ± 0.00358; XGBoost 0.23855 ± 0.00339. Holdout untouched. | `reports/model_selection/v1/training_cv_results.csv` |
| 2026-12-07 | Final 20% holdout evaluation | XGBoost ROC-AUC 0.75892 and AP 0.25122; logistic ROC-AUC 0.75049 and AP 0.23553. Confusion matrices and all required metrics saved. | `reports/model_selection/v1/holdout_metrics.csv` |
| 2026-12-07 | Thin-file feature ablation | Without EXT_SOURCE: ROC-AUC 0.70352 and AP 0.18401 vs standard 0.75892 and 0.25122; same holdout and XGBoost model family. | `reports/model_selection/v1/feature_variant_comparison.csv` |
| 2026-12-10 | Sigmoid calibration | Standard Brier 0.06755 -> 0.06822; thin-file Brier 0.07059 -> 0.07105. Ranking metrics were unchanged. | `reports/calibration/v1/calibration_metrics.json` |
| 2026-12-10 | Cost-based threshold sweep | Equal/FN-5x/FN-10x minimum-cost thresholds were 0.72/0.13/0.07 for standard and 0.85/0.14/0.08 for thin-file. | `reports/threshold_analysis/v1/optimal_thresholds.csv` |

## Weekly log

### Week of 7 December 2026

- Planning documents completed (PRD, architecture, security, frontend spec, ticket list, this file).
- Local scaffold started for CL-001. User selected Next.js and decided gender and age will appear as app inputs.
- Hosting, deadlines, paper format and GitHub publishing remain undecided. Planning documents need a privacy review before publishing.
- Three dataset-related research citations were added to README and `paper/references.bib`; Google Scholar confirmation and citation into the paper draft are still pending.
- Kaggle CLI is not required: the provided local files were used and README documents manual placement under the Git-ignored `data/` directory.
<<<<<<< HEAD
- Both application tables were validated; CL-002 and CL-003 are complete, with CL-004 literature verification pending.
- CL-002 through CL-003 and CL-010 through CL-018 are complete. XGBoost is the selected and saved standard model; sigmoid calibration and cost-threshold analysis are complete.
- CL-017 used 246,008 training rows for 3-fold sigmoid calibration and one untouched 61,503-row holdout evaluation. CL-018 used FP cost 1 and FN cost 5; standard minimum-cost threshold 0.133520 and thin-file threshold 0.151610.
- Training-only CV, the user's model selection, final holdout evaluation, and standard/thin-file artifact checks are complete. The model comparison is a single-split result and has not been significance-tested.
- Corrected stale project-status notes and made rerunning the standard artifact saver preserve an integrity-checked thin-file artifact. All 14 unit tests pass, `pip check` is clean, and approximately 1.7 GB is free on C:.
=======
- Both application tables were validated; CL-002, CL-003 and CL-004 are complete.
- CL-002 through CL-003 and CL-010 through CL-016 are complete. XGBoost is the selected and saved standard model; calibration and threshold analysis remain pending.
- Training-only CV, the user's model selection, final holdout evaluation, and standard/thin-file artifact checks are complete. The model comparison is a single-split result and has not been significance-tested.
- Corrected stale project-status notes and made rerunning the standard artifact saver preserve an integrity-checked thin-file artifact. All 14 unit tests pass, `pip check` is clean, and approximately 1.7 GB is free on C:.

### Week of 10 December 2026

- CL-004 is complete: three dataset-related publications were independently checked through Crossref, OpenAlex and arXiv. Google Scholar remained blocked by request verification.
- CL-017 and CL-018 are complete: Platt/sigmoid calibration and cost-threshold sensitivity are saved under `reports/calibration/v1/` and `reports/threshold_analysis/v1/`.
- Calibration and threshold results use only aggregate holdout values; no applicant-level predictions are exported.
- The 20-test Python suite passes.
- Calibration slightly worsened the holdout Brier score for both variants; this is recorded rather than presented as a calibration improvement.
- Real false-positive and false-negative costs remain a product/analyst decision. CL-038 and CL-046 will consume the confirmed cost inputs later.

### Template for later weeks

- **Done:**
- **Blocked by:**
- **Decisions made:**
- **Plan for next week:**

## Document index

| File | Purpose |
|---|---|
| 01_PRD_CreditLens.docx | What is being built and why |
| 02_Technical_Architecture_CreditLens.docx | Components, data flow, API, data model |
| 03_Security_and_Access_CreditLens.docx | Roles, authentication, security requirements |
| 04_Frontend_Spec_CreditLens.docx | Screens, behaviour, fields, wording |
| 05_Feature_Ticket_List_CreditLens.docx | Actionable tasks with definitions of done |
| Progress.md | This file |
>>>>>>> 6e133a9 (Add cost-based threshold analysis for calibrated XGBoost variants)
