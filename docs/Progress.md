# CreditLens: Project Progress

Track overall development of the Home Credit default-risk lab, research paper and CreditLens web app.

**Owner:** Hayat (Student ID 231994), Air University, Islamabad (FCAI)  
**Last updated:** 11 December 2026
**Current phase:** E1 Modeling complete; E2 research experiments in progress; E3 API complete; E4 Frontend in progress
**Overall completion:** 64 of 71 in-scope items (90%); one item is N/A

---

## How to use this file

- Tick a box (`- [x]`) when the item meets its definition of done in the Feature Ticket List.
- Mark items outside the professor-approved project scope as N/A and exclude them from completion totals.
- Update the progress table and the date at the top after each work session.
- Record every important decision, blocker and weekly summary below, so the paper's method section can be written from facts.
- Priority tags: **P0** needed for lab and first draft, **P1** platform core and main research, **P2** enhancement. Size: **S** under half a day, **M** about one day, **L** two days or more.

## Progress summary

| Area | Done | Total | % | Status |
|---|---|---|---|---|
| Phase 0: Planning and documents | 12 | 14 | 86% | In progress |
| E0: Setup and Data | 4 | 4 | 100% | Complete |
| E1: Modeling (Lab Core) | 9 | 9 | 100% | Complete |
| E2: Research Experiments | 6 | 8 | 75% | In progress |
| E3: Backend and API | 10 | 10 | 100% | Complete |
| E4: Frontend | 9 | 11 | 82% | In progress |
| E5: Security and Access | 5 | 6 | 83% | In progress |
| E6: DevOps and Quality | 5 | 5 | 100% | Complete |
| E7: Research Paper | 4 | 4 | 100% | Complete |
| **Total** | **64** | **71** | **90%** | One ticket is N/A |

## Next actions

1. Complete CL-023 as an application-only feature-set and external-score ablation; supplementary-table aggregates are outside the professor-approved scope.
2. Complete CL-042 end to end by defining the lower risk-band cut-off and verifying the integrated form/API result flow; keep the compact candidate's separate fairness audit outstanding before any deployment beyond the research demo.
3. CL-001 is complete; the public repository is https://github.com/hayat-ishfaq/Home-Credit and `main` tracks `origin/main`.
4. CL-070 Dockerfiles and Docker Compose is complete at repository level; runtime Compose startup remains unverified because Docker is unavailable in this environment.
5. CL-071 deployment remains blocked until a hosting choice is made.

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

- [x] **CL-001** Create GitHub repository and folder structure (P0, S)
- [x] **CL-002** Download Kaggle data and write the data dictionary (P0, S)
- [x] **CL-003** Exploratory data analysis notebook (P0, M)
- [x] **CL-004** Validate the dataset through research papers (P0, S)
- **CL-005 — N/A:** Professor approved an application-train/test-only scope; supplementary-table aggregation is not required.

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

- [x] **CL-020** Leakage-safe benchmark of extended models (P1, L)
- [ ] **CL-021** Replicate the base paper setup (P1, M) — exact replication is not supported by the paper's undisclosed split, seed, preprocessing details and most hyperparameters; the prior SMOTE-before-split run is explicitly not a faithful or leakage-safe replication
- [x] **CL-022** Imbalance handling comparison (P2, M)
- [ ] **CL-023** Application-only feature-set and external-score ablation (P1, L) — complete the ablation using `application_train.csv`; no supplementary-table aggregates are in scope
- [x] **CL-024** Significance tests (P1, M)
- [x] **CL-025** SHAP global, dependence and stability analysis (P1, L)
- [x] **CL-026** Fairness audit (P1, M)
- [x] **CL-027** Select the 10 to 15 app inputs (P0, S)

### E3: Backend and API

- [x] **CL-030** FastAPI skeleton and health endpoint (P0, S)
- [x] **CL-031** Model loader with checksum verification (P0, M)
- [x] **CL-032** POST /score with schema validation (P0, M)
- [x] **CL-033** Reason codes from SHAP (P0, M)
- [x] **CL-034** Thin-file mode and /score/compare (P0, S)
- [x] **CL-035** Batch endpoint (P1, M)
- [x] **CL-036** Database schema and migrations (P1, M)
- [x] **CL-037** History endpoints (P1, M)
- [x] **CL-038** Settings endpoint for cost and threshold (P1, S)
- [x] **CL-039** Model information and fairness endpoints (P2, M)

### E4: Frontend

- [x] **CL-040** Next.js project, layout and design tokens (P0, M)
- [x] **CL-041** Score Applicant form with validation (P0, M)
- [ ] **CL-042** Result panel (P0, M)
- [ ] **CL-043** Thin-file switch and compare view (P0, M)
- [x] **CL-044** Batch upload screen (P1, M)
- [x] **CL-045** History list and detail (P1, M)
- [x] **CL-046** Cost and threshold screen (P1, M)
- [x] **CL-047** Model information page (P2, S)
- [x] **CL-048** Fairness dashboard (P2, M)
- [x] **CL-049** Dashboard home (P2, S)
- [x] **CL-050** Admin screens (P2, M)

### E5: Security and Access

- [x] **CL-060** Authentication (P1, M)
- [x] **CL-061** Role-based access control (P1, M)
- [x] **CL-062** API keys and rate limiting (P2, M)
- [x] **CL-063** Upload limits and CSV sanitization (P1, S)
- [x] **CL-064** Audit logging (P2, S)
- [x] **CL-065** Secrets and repository hygiene (P0, S)

### E6: DevOps and Quality

- [x] **CL-070** Dockerfiles and Docker Compose (P1, M)
- [ ] **CL-071** Deploy the demo (P1, M)
- [x] **CL-072** Automated tests (P1, M)
- [x] **CL-073** README, requirements and screenshots (P0, S)
- [x] **CL-074** End-to-end demo script (P2, S)

### E7: Research Paper

- [x] **CL-080** Fill the draft with real tables and figures (P0, L)
- [x] **CL-081** Related work and reference check (P0, M)
- [x] **CL-082** Discussion, limitations and conclusion (P1, M)
- [x] **CL-083** Final proofread and originality check (P1, S)

## Decisions log

| Date | Decision | Reason |
|---|---|---|
| 2026-12-10 | Admin-created users receive an Admin-supplied temporary password and must change it at first sign-in | User-selected CL-050 account-provisioning policy; plaintext credentials are excluded from audit events |
| 2026-12-10 | Docker Compose will use PostgreSQL plus separate API and Next.js containers | CL-070 deployment packaging uses a migration-before-start API command and the browser-reachable API URL as a build argument |
| 2026-12-11 | Automated quality uses GitHub Actions for backend tests, migration checks, frontend lint and frontend build | CL-072 keeps the existing test suite and production build executable in CI without publishing a container or GitHub remote |
| 2026-12-11 | Secret and repository hygiene excludes credentials, databases, private keys and raw data | CL-065 documents safe secret handling and keeps `.env`, key, database and data patterns out of Git and Docker contexts |
| 2026-12-11 | The research draft uses real saved holdout, calibration, fairness and SHAP artifacts | CL-080 and CL-081 populate the draft and validate the three local bibliography entries; venue formatting remains pending |
| 2026-12-11 | Docker packaging uses separate PostgreSQL, API and Next.js services | CL-070 is complete in-repository; local container startup could not run because Docker is unavailable |
| 2026-12-11 | The public GitHub repository is hayat-ishfaq/Home-Credit on branch main | CL-001 is complete; the local main branch tracks origin/main |
| 2026-12-11 | The research dataset scope is `application_train.csv` and `application_test.csv` only | User confirmed the professor approved this scope; supplementary-table aggregation is not required |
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
| 2026-12-10 | The applicant form uses 14 selected fields; age and gender are optional | User-selected fields; evaluate separate standard (14-field) and thin-file (13-field) model candidates before API integration |
| 2026-12-10 | Authentication uses Argon2id, 15-minute access tokens, 30-day rotating refresh sessions and five-failure/15-minute lockouts | CL-060 implementation defaults; refresh credentials are HttpOnly/SameSite=Strict and Secure by default |
| 2026-12-10 | Scoring is limited to Risk Managers and Analysts; Admin, health, auth and API-documentation access is explicitly controlled | CL-061 uses database-backed roles on every request, blocks normal access during forced password change, and fails closed if an API route has no explicit policy |
| 2026-12-10 | Cost ratio and decision threshold are versioned; ratio changes do not auto-select a threshold | CL-038 retains a 5:1 illustrative research default and the existing 0.5 scoring default; Risk Managers provide the active threshold explicitly |
| 2026-12-10 | Risk Managers and Analysts manage their own API keys; Admins can view and revoke any key | User-selected CL-062 policy; API keys are scoped and one-time secrets |
| 2026-12-10 | Rate limits are 120 requests/IP, 60/key, 30 score/key and 10 batch/key per minute | User-selected standard CL-062 profile; atomic counters are database-backed |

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

## CL-034 Thin-file scoring and comparison (complete)

- `POST /score` accepts standard and thin-file variants. Thin-file scoring ignores the three `EXT_SOURCE` values while continuing to reject unrelated unexpected fields.
- `POST /score/compare` returns standard and thin-file scores for the same applicant in one response.
- Added service tests for feature handling, comparison results, and non-mutation of the request, plus an API integration test against a real application row.

## CL-033 SHAP reason codes (complete)

- `/score` and `/score/compare` include up to five typed local SHAP contributions, with direction labels and no applicant values in the explanation.
- SHAP failures and invalid contribution shapes now surface as request failures instead of silently returning an empty explanation.
- An API test verifies that a real application-row score includes finite, directional reason codes.

## CL-035 Batch scoring (complete)

- Added `POST /score/batch` for 1–100 applicants per request, using one selected model variant for the batch.
- Each applicant is schema-validated and scored through the same single-applicant service path, including SHAP reasons.
- Empty and oversized batches return HTTP 422. If any applicant is invalid, the request fails without returning partial results.
- The batch limit of 100 was selected by the user.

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
- Three dataset-related research citations were added to README and `paper/references.bib`.
- Kaggle CLI is not required: the provided local files were used and README documents manual placement under the Git-ignored `data/` directory.

### Week of 10 December 2026

- CL-004 is complete: three dataset-related publications were independently checked through Crossref, OpenAlex and arXiv. Google Scholar remained blocked by request verification.
- CL-017 and CL-018 are complete: sigmoid calibration and cost-threshold sensitivity are saved under `reports/calibration/v1/` and `reports/threshold_analysis/v1/`.
- Calibration and threshold results use only aggregate holdout values; no applicant-level predictions are exported.
- Calibration increased recall at threshold 0.5 but worsened both Brier score and 10-bin ECE for standard and thin-file variants; these negative calibration results are reported rather than framed as an improvement.
- Cost profiles are illustrative assumptions, not real applicant-review or default-loss costs.
- The project scope is limited to `application_train.csv` and `application_test.csv`; supplementary tables are excluded.
- The existing `backend/` service supplies `/health`, checksum-verified model loading, and the schema-validated `/score` endpoint (CL-030 through CL-032).
- CL-036 is complete: SQLAlchemy models and an Alembic initial migration define all eight database tables. SQLite migration upgrade/downgrade and schema parity pass locally; PostgreSQL is supported by the configured URL but was not tested against a running server. Application records store a hash field only, and the scoring API is not yet wired to persist data.
- CL-020 is complete: logistic regression, random forest, XGBoost, LightGBM and CatBoost were compared using 3-fold, 2-repeat stratified CV (six folds per model) on the 246,008 saved training rows. Only `application_train.csv` and its saved training indices were used; the holdout and `application_test.csv` were not used. Fold-level metrics and mean/SD summaries are under `reports/model_selection/v1/`. XGBoost had the highest mean PR-AUC (0.23863), followed by CatBoost (0.23761), LightGBM (0.23659), logistic regression (0.22447) and random forest (0.21484). Configurations were fixed rather than tuned in this benchmark.
- CL-021 remains incomplete for exact paper replication. The historical SMOTE-before-split exercise fits preprocessing and applies SMOTE to all 307,511 labeled `application_train.csv` rows before a stratified 80/20 split, producing 565,372 balanced rows; it is intentionally leakage-prone and is not treated as a faithful replication. A separate best-effort reconstruction now uses the saved stratified seed-42 split, training-only preprocessing and SMOTE, and XGBoost depth four as reported by the paper. At threshold 0.5, XGBoost predicted no positives (accuracy 0.91927, recall 0), matching the majority-class accuracy; logistic regression had average precision 0.23151 and XGBoost 0.22253. These are descriptive, not directly comparable to the paper because its split, threshold, prevalence, most hyperparameters, and feature-engineering details are undisclosed. Supplementary tables remain unavailable. Notebook, metrics and metadata are under `notebooks/02_base_paper_comparison.ipynb` and `reports/model_selection/v1/best_effort_paper_reconstruction*`.
- CL-022 is complete: the four imbalance strategies were compared using the same six XGBoost CV folds as CL-020, with resampling and class-weight calculation limited to each training fold. No resampling led on mean ROC-AUC (0.75577), PR-AUC (0.23863) and Brier score (0.06804); class weights had near-equal PR-AUC (0.23831) but substantially worse Brier score (0.18921). Undersampling and SMOTE had mean PR-AUCs of 0.23397 and 0.22314. The no-resampling arm matched CL-020's XGBoost fold metrics exactly. Outputs are under `reports/imbalance_handling/v1/`.
- CL-024 is complete: XGBoost was compared with the other four CL-020 models on the same six folds using the Nadeau-Bengio corrected resampled t-test for primary PR-AUC, with Holm-Bonferroni correction across four comparisons. XGBoost's mean PR-AUC differences were +0.00102 vs CatBoost (adjusted p=0.157; not significant), +0.00203 vs LightGBM (adjusted p=0.021), +0.01415 vs logistic regression (adjusted p<0.001), and +0.02378 vs random forest (adjusted p<0.001). Corrected 95% intervals and paired fold differences are under `reports/significance/v1/`. Six-fold inference is approximate and has limited power; because XGBoost was selected on these same folds, comparisons are exploratory and do not correct for model-selection bias. Other metrics are descriptive only.
- CL-025 is complete: selected XGBoost was refit on three folds for each of seeds 42, 43 and 44, using only the saved 246,008-row training partition. Tree SHAP was calculated on up to 1,000 validation rows per run, with encoded and engineered attributions grouped to the original input fields. Across 120 inputs, mean pairwise Spearman rank correlation was 0.901 (minimum 0.870) across 36 run pairs. `ORGANIZATION_TYPE`, `EXT_SOURCE_3`, `EXT_SOURCE_2`, `OCCUPATION_TYPE` and `AMT_GOODS_PRICE` were the top five by mean absolute SHAP; `DAYS_BIRTH` and `CODE_GENDER` ranked 14th and 15th by that global importance ordering, respectively, and remain subject to the recorded sensitive-attribute decision. Validation-fold permutation importance for each run's SHAP top 20 showed the strongest mean PR-AUC drops for `EXT_SOURCE_3` (0.0628), `EXT_SOURCE_2` (0.0420) and `AMT_GOODS_PRICE` (0.0269). Global/dependence plots, rank tables and permutation comparisons are under `reports/explanations/v1/`. The holdout and `application_test.csv` were not used; permutation is limited to per-run SHAP leaders and importance is associational, not causal.
- CL-026 is complete: the checksum-verified CL-017 calibrated standard model was compared with a same-parameter XGBoost model refit with gender dropped and age masked, using training-only sigmoid calibration for both. At the fixed 0.5 threshold on the 61,503-row holdout, gender max-minus-min approval/TPR/FPR gaps were 0.75/2.57/0.40 percentage points with sensitive inputs and 0.45/1.21/0.21 points without. Across the EDA's six age bands, the corresponding gaps were 2.13/7.80/1.61 points with sensitive inputs and 3.43/12.14/2.27 points without. Removing the sensitive inputs reduced the gender gaps but increased the age gaps, consistent with possible proxy effects; the result is descriptive, not causal or a legal-compliance conclusion. The 65+ group had 59 actual defaults and zero flagged at this threshold in either model. Gender `XNA` (n=2) remains in group-level output but is excluded from gap summaries by the predeclared 100-applicant minimum. Tables, metadata and the gap plot are under `reports/fairness/v1/`.

- CL-027 is complete: the user-approved 14 form fields were retained exactly, with `DAYS_BIRTH` and `CODE_GENDER` optional. A separate standard candidate uses all 14 fields; its thin-file companion uses 13 and excludes only `EXT_SOURCE_1`. Each variant selected among three XGBoost depths using 3-fold CV on the saved training partition, then received training-only sigmoid calibration and one holdout evaluation. On the 61,503-row holdout, compact standard ROC-AUC/average precision were 0.69099/0.17515 and compact thin-file 0.67650/0.16249; corresponding full-input results were 0.75892/0.25122 (120 inputs) and 0.70352/0.18401 (117 inputs). At threshold 0.5, compact recall was 0.00987 and 0.00282, respectively, versus 0.05579 and 0.01309 for the full-input variants. These single-split results are exploratory and show a substantial performance reduction; they are not independent generalization evidence. Candidate artifacts are isolated in `models/app_input/v1/`, with aggregate reports in `reports/app_input_model/v1/`. Checksums, reload via the backend `ModelLoader`, null age/gender scoring, and provenance passed. The current API models were not replaced; CL-026 did not audit these compact candidates, so they are not ready for deployment.

- CL-060 is complete: added `POST /auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/change-password` and `GET /auth/me`. Passwords use Argon2id, and new passwords must be at least 10 characters and pass zxcvbn's strength threshold. Access tokens are HS256-signed, expire after 15 minutes and use `AUTH_JWT_SECRET`; opaque refresh tokens expire after 30 days, are stored as hashes, rotate on refresh and are revoked on logout or password change. The refresh cookie is HttpOnly, SameSite=Strict and Secure by default. Hashed account/IP identifiers in `login_throttles` enforce five failures per 15-minute window followed by a 15-minute lockout; login failures share a generic response. Added an environment-driven administrator bootstrap that requires a password change on first use and does not provide public registration. Migration `ee6d9f69fb1a` adds refresh sessions, login throttles and the forced-password-change flag. Eight auth tests cover login, account/IP lockouts, password policy, forced change, refresh rotation/revocation, missing-secret failure and admin bootstrap. At CL-060 completion scoring was unprotected; CL-061 now secures those routes as recorded below.
- CL-061 is complete for the currently implemented routes. Scoring, comparison and batch routes allow Risk Managers and Analysts and deny Admins; authenticated routes require a live account with the current database role, and forced-password-change accounts cannot use normal protected functionality. Health and authentication-session endpoints declare explicit public policies; interactive API documentation requires authentication. Startup validation rejects any API route without exactly one policy. Tests cover each scoring role, denied Admin and anonymous access, forced password change, immediate role-change enforcement, protected documentation and deny-by-default validation.
- CL-037 is complete for the current API data model. Successful single, compare and batch scoring requests now persist prediction results, model versions, source, timestamps and owner IDs; applicant features are represented only by their SHA-256 hash. `GET /predictions` supports ID search, date, model variant, source and binary-outcome filters with bounded pagination; prediction details include reason codes. Analysts see only their own predictions and batch jobs, Risk Managers can see all, Admins are denied, and foreign object IDs return a generic 404. Migration `ea1dcab862fa` adds prediction source and batch-job linkage. Risk-band filtering remains deferred until the product defines a lower band cut-off; no arbitrary boundary was introduced.
- CL-038 is complete: `GET /settings/cost` is available to all account roles and Risk-Manager-only `PUT /settings/cost` appends versioned cost-ratio and threshold values to the existing settings table. The latest threshold is applied to single, compare and batch scoring and saved on every prediction. Version 0 reports the existing 0.5 scorer default and the illustrative 5:1 ratio used by the threshold-analysis script; these are not real lending costs. The endpoint stores the Risk Manager's ratio but does not optimize thresholds from holdout data. Tests cover role permissions, validation, append-only versions and threshold propagation.
- CL-039 is complete: `GET /models` returns verified active-model metadata, aggregate variant metrics and calibration curves to Admins, Risk Managers and Analysts. `GET /fairness` returns aggregate fairness group metrics and gap summaries to Admins and Risk Managers only. Both routes require authentication, validate stored report provenance against the active model metadata, and fail closed with 503 if report content is missing or invalid. API tests cover each model-information role, fairness role restrictions, authentication, report values, invalid metrics and response schemas; all 39 backend tests pass.
- CL-040 is complete: scaffolded a TypeScript, Tailwind and Next.js App Router frontend with a responsive sidebar, mobile menu, design tokens, accessible focus/skip navigation, a research-safe starter dashboard and a typed API request helper. The helper accepts caller-supplied access tokens without persisting them and maps 401, 403, 422, 429 and server errors to user-facing messages. `npm run lint` and `npm run build` passed; a browser smoke check confirmed the dashboard renders and the mobile navigation opens without horizontal overflow. Feature routes are reserved for later frontend tickets.
- CL-041 is complete: added the complete CL-027 14-field applicant form, with required/optional labels, training-data category options, input bounds, blur/submit validation, inline errors, first-invalid-field focus, reset, and a synthetic sample. The age, employment and ID-issue year values are converted to negative day counts; blank optional fields become `null`. The form posts validated synthetic or approved test data to `POST /predict`; the full-input models used by `/score` remain unchanged.
- CL-042 result-panel UI is implemented but remains incomplete against its end-to-end definition of done. The score page now calls the checksum-verified compact candidate through `POST /predict`, displays the actual returned probability/reasons, and reports backend errors without fabricating a result. The request is restricted to Analysts and Risk Managers; compact artifacts remain separate from active full-input models. The candidate's own fairness audit and the product's lower risk-band cut-off are still outstanding, so it remains a research demo and CL-042 is not marked complete.
- CL-047 is complete: the authenticated `/models` page displays the active model version and provenance-backed metadata, both variants' aggregate holdout metrics, an accessible before/after calibration chart and explicit known limits. Added shared sign-in, session restoration and logout controls; access tokens remain in memory and refresh tokens stay in the HttpOnly cookie. Credentialed CORS is restricted to configured explicit frontend origins. Frontend lint/build and all 40 backend tests pass.
- CL-048 is complete: the `/fairness` dashboard is limited in the UI to Admins and Risk Managers and consumes the protected aggregate fairness endpoint. Selectors compare gender or age-band groups, model variants, and approval/TPR/FPR; accessible charts, group-level tables, max-minus-min gaps, minimum-size exclusions and explanatory caveats are shown without pass/fail judgments or applicant-level data. Frontend lint/build passed; browser checks covered selectors, null-rate handling, role restriction and mobile width.
- CL-045 is complete: `/history` uses the owner-scoped prediction endpoint for ID search, model/source/outcome/date filters and pagination; read-only detail pages show saved prediction metadata and reason codes without applicant inputs. Analysts and Risk Managers can access history; Admins are denied in the UI as well as by the API. Frontend lint and production build pass.
- CL-049 is complete: the dashboard keeps its quick actions and now loads active model metadata and the current versioned threshold from authenticated endpoints. The recent-predictions widget requests only the first five records for Analysts and Risk Managers, linking to read-only details; Admins and signed-out users are not sent prediction-history requests. Loading, error, empty, password-change and role-restricted states are explicit. Frontend lint and production build pass.
- CL-046 is complete: the authenticated cost-and-threshold screen compares standard and thin-file variants, explores the 0.01 holdout sweep with an illustrative cost curve, displays the selected confusion matrix, and lets Risk Managers save versioned thresholds and cost ratios. Added `GET /settings/cost/analysis`, which serves provenance-checked aggregate counts only; no applicant-level values or automatically recommended threshold are exposed. Frontend lint/build and all seven cost-settings API tests pass.
- CL-044 is complete: the role-restricted `/batch` page downloads exact-schema templates, validates UTF-8 CSVs in-browser, reports rejected rows, scores valid rows only after an explicit action, and displays/downloads aligned results without applicant feature values. Added authenticated `GET /score/schema` from the active model pipeline; uploads are limited to 5 MB and the API's 100-row maximum. Frontend lint/build, the 16 scoring API tests, and focused CSV parser/export assertions pass.
- CL-063 is complete for the browser CSV workflow: extension/content-type/UTF-8/schema/row checks reject unsuitable files before scoring, and exported CSV cells are prefixed when formula-like. The existing JSON batch endpoint enforces the stricter 100-applicant limit; applicant features are sent only when the user explicitly starts scoring and are not persisted by the API.
- CL-064 is complete: the Admin-only, paginated, read-only audit API records sign-in success/failure, user creation/activation/deactivation, role changes, cost-setting changes, API-key creation/revocation, and batch scoring success/failure with actor, target, time, and source IP. Passwords and applicant features are excluded; the application exposes no audit-edit operation.
- CL-062 is complete: Risk Managers and Analysts create, list, and revoke their own 32-byte-random API keys; Admins can list or revoke any key. Keys are stored as hashes, shown once, scoped to score/batch routes, and accepted only through `X-API-Key`. Added database-backed atomic per-IP, per-key, and per-endpoint fixed-window quotas (120/IP, 60/key, 30 score/key, 10 batch/key per minute) with HTTP 429 and `Retry-After`. Key creation/revocation is audited. Migration, lifecycle/scope/rate-limit tests, and the complete backend suite pass.
- CL-050 is complete: Admin-only `/admin/users`, `/admin/api-keys`, and `/admin/audit-logs` screens provide account provisioning/search/role/status management, key oversight/revocation, and read-only event review. Admin-created accounts require a strong temporary password and forced change at first sign-in. Deactivation revokes refresh sessions and API keys; Administrators cannot demote or deactivate their own account. The frontend hides Admin navigation from non-Admins and uses authenticated, no-store requests. Frontend lint/build and all 61 backend tests (26 subtests) pass.
- CL-072 is complete: GitHub Actions now runs Alembic upgrades/checks, all backend tests, frontend ESLint, and the Next.js production build on pushes and pull requests. Docker and hosting behavior remain separate CL-070/CL-071 concerns.
- CL-073 is complete: the README now provides pinned Python/npm setup, local API/frontend startup, initial-admin bootstrap, Docker and quality commands, and dataset/model caveats. It includes local signed-out dashboard and batch-page screenshots under `docs/screenshots/`.
- CL-074 is complete: [docs/end-to-end-demo.md](end-to-end-demo.md) provides a written local walkthrough for sign-in, roles, applicant scoring caveats, thin-file status, batch upload, cost/threshold settings and Admin oversight. It explicitly avoids fabricated scores and real applicant data.
- CL-065 is complete: `.gitignore` and `.dockerignore` exclude environment files, databases, private keys and raw data; `SECURITY.md` documents secret handling, credential rotation and private vulnerability reporting. No credential or private-key files are tracked.
- CL-080 is complete: [paper/draft.md](../paper/draft.md) is populated with the source hash, fixed split, real holdout/calibration/fairness/SHAP/significance and compact-form results, plus source-linked tables and figure references.
- CL-081 is complete: [paper/references-check.md](../paper/references-check.md) documents the three verified bibliography entries and [paper/references.bib](../paper/references.bib) contains machine-readable BibTeX. A target venue/template still remains an open question for final formatting.
- CL-082 is complete: [paper/draft.md](../paper/draft.md) includes explicit discussion of calibration, thin-file robustness, significance, fairness and compact-form limitations.
- CL-083 is complete for draft readiness: [paper/final-review.md](../paper/final-review.md) records the proofread/originality checklist. Final institutional formatting and plagiarism review require the user and venue, and are not represented as completed by this repository.
- CL-070 is complete at repository level: PostgreSQL, API and production Next.js Dockerfiles plus `docker-compose.yml` are present, with migration-on-start API startup and health checks. Container execution is environment-dependent and Docker is unavailable on this host.
- CL-001 is complete: the public GitHub repository exists at https://github.com/hayat-ishfaq/Home-Credit and the local `main` branch tracks `origin/main`.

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
