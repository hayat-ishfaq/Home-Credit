# CreditLens

CreditLens is a research and demonstration project for Home Credit default-risk
prediction. It combines a reproducible machine-learning pipeline with a web
platform that presents calibrated risk estimates and plain-language reasons.

> **Decision support only.** This project uses public competition data. Do not
> enter real personal information or use its outputs for real lending decisions.
> Repository secret handling and reporting guidance are in [SECURITY.md](SECURITY.md).

## Repository

The public source repository is
[hayat-ishfaq/Home-Credit](https://github.com/hayat-ishfaq/Home-Credit).

## Project status

Planning documents are in `docs/`. Dataset intake, application-table EDA,
leakage-safe model comparison, holdout evaluation, and standard/thin-file model
artifacts, calibration, threshold analysis, SHAP stability analysis, and the
gender/age fairness audit are complete. CL-027's compact form-model candidates
are exposed through a separate research-only `POST /predict` endpoint for the
14-field form. Their holdout metrics are lower than the full-input models, and
their separate holdout audit found low default recall across demographic groups. The backend API core is in place; see
[docs/Progress.md](docs/Progress.md) for remaining work.

## Data

Place only `application_train.csv` and `application_test.csv` from the Home
Credit Default Risk competition under `data/`; the `data/` directory is
excluded from Git. Supplementary tables are out of scope.
The uploaded tables have been validated: `application_train.csv` has 307,511
rows and 122 columns, including `TARGET`; `application_test.csv` has 48,744
rows and 121 columns and does not include `TARGET`. The training-table column
inventory, observed types, missingness and paraphrased descriptions are in
[docs/data_dictionary.csv](docs/data_dictionary.csv).
The EDA notebook is [notebooks/01_application_eda.ipynb](notebooks/01_application_eda.ipynb);
its derived summaries and figures are saved under `reports/eda/`. The notebook
uses the labeled training table only.

Dataset shape, target and data quality checks are recorded in
[docs/Progress.md](docs/Progress.md).

Column descriptions were paraphrased from Home Credit's competition
description file. The uploaded files did not include that file, so the public
copy was consulted at a [pinned source revision](https://raw.githubusercontent.com/giulianoojeda/CreditRiskScore/d0ba20e2d4b536b8d6de737ff7d8b222b7bb9ec4/dataset/HomeCredit_columns_description.csv).

## Setup and run

### Quick web demo

Use Python 3.13, Node.js 22 and a local shell from the project root. The
following setup does not publish or expose the application outside localhost.

```powershell
python -m pip install -r requirements.txt
alembic upgrade head

$env:AUTH_JWT_SECRET = "replace-with-a-local-random-secret-at-least-32-characters"
$env:AUTH_COOKIE_SECURE = "false"
$env:CORS_ALLOWED_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"
$env:ADMIN_EMAIL = "admin@example.test"
$env:ADMIN_INITIAL_PASSWORD = "Replace7-This-Local-Password!"
python -m backend.app.security.bootstrap_admin

python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:3000`. Sign in with the bootstrap administrator, then
change the initial password through the account control. Use only synthetic
applicant data. The API is available at `http://127.0.0.1:8000/health`.

From the project root, install the pinned Python dependencies and create the
reproducible stratified split:

```powershell
python -m pip install -r requirements.txt
python -m src.ml.splits
python -m src.ml.model_selection
python -m src.ml.research_benchmark
python -m src.ml.paired_significance
python -m src.ml.shap_analysis
python -m src.ml.fairness_audit
python -m src.ml.base_paper_replication
python -m src.ml.paper_reconstruction
python -m src.ml.imbalance_comparison
python -m src.ml.model_evaluation
python -m src.ml.model_artifacts
python -m src.ml.thin_file
python -m src.ml.calibration
python -m src.ml.threshold_analysis
python -m src.ml.app_input_model
python -m unittest discover -s tests -v
python -m unittest backend.tests.test_health -v
python -m uvicorn backend.app.main:app --reload
```

The split indices and provenance metadata are written to
`reports/splits/v1/`. Preprocessing is built as a scikit-learn pipeline; fit it
only on the training indices and transform the holdout only for final
evaluation. `src.ml.model_selection` compares logistic regression, LightGBM
and XGBoost with the same three-candidate, three-fold stratified CV budget
inside the training split; it does not use or score the holdout.
`src.ml.research_benchmark` compares logistic regression, random forest,
XGBoost, LightGBM and CatBoost using fixed configurations and 3-fold,
2-repeat stratified CV on the saved training indices. It writes fold-level
metrics and mean/standard-deviation summaries under
`reports/model_selection/v1/`; it does not use the holdout or
`application_test.csv`.
`src.ml.base_paper_replication` preserves a legacy SMOTE-before-split exercise.
It is intentionally leakage-prone and is not a faithful reproduction of the
paper: the paper does not disclose its split, seed, most hyperparameters, or
enough preprocessing detail. The professor-approved project scope uses only
`application_train.csv` and `application_test.csv`; supplementary-table
aggregation is intentionally out of scope. The resampled test set has a
different class balance, so these
legacy results must not be used for model selection or production. The
[base-paper comparison notebook](notebooks/02_base_paper_comparison.ipynb)
lists the supported comparisons and deviations.
`src.ml.paper_reconstruction` is a separate best-effort comparison: it uses the
saved stratified 80/20 seed-42 split, fits preprocessing and SMOTE on training
rows only, holds XGBoost depth at the paper-reported four, and evaluates on the
untouched holdout. Its fixed threshold-0.5 results and assumptions are saved in
`reports/model_selection/v1/best_effort_paper_reconstruction*`; it is not an
exact replication, and it does not tune to match the paper.
`src.ml.imbalance_comparison` compares no resampling, fold-specific XGBoost
class weighting, SMOTE and random undersampling on the same repeated folds.
Resampling and class-weight calculation use training-fold data only; validation
folds retain the natural class balance.
`src.ml.paired_significance` compares XGBoost with the other CL-020 models on
the same six folds. It applies the Nadeau-Bengio corrected resampled t-test to
PR-AUC, Holm-Bonferroni correction across the four comparisons, and reports
corrected 95% intervals. Other metric differences are descriptive only; the
six-fold inference is approximate and has limited power. XGBoost was selected
using these same folds, so the comparisons are exploratory and do not correct
for model-selection bias.
`src.ml.shap_analysis` fits the selected XGBoost configuration on three
training-only folds for each of three seeds, then explains up to 1,000
validation rows per run with Tree SHAP. Encoded and engineered contributions
are grouped back to original application inputs. It writes global and
dependence plots, feature ranks and pairwise rank stability, and validation
PR-AUC permutation comparisons under `reports/explanations/v1/`. The holdout
and `application_test.csv` are not used; permutation importance is restricted
to each run's SHAP-leading features.
`src.ml.fairness_audit` compares the checksum-verified, calibrated standard
model with an XGBoost model refit without gender and age inputs, using the same
selected hyperparameters and training-only sigmoid calibration. It reports
approval-rate, TPR and FPR by gender and the EDA's age bands at the fixed 0.5
threshold, plus max-minus-min gaps; groups under 100 applicants remain in the
group table but are excluded from gap summaries. The saved holdout is used only
for this final group evaluation, and `application_test.csv` is not used.
Results are under `reports/fairness/v1/`; the comparison is descriptive and
does not establish legal compliance or causal fairness.
`src.ml.app_input_model` trains and calibrates separate compact XGBoost
candidates for the approved applicant form: 14 inputs for standard mode and 13
for thin-file mode, which excludes only `EXT_SOURCE_1`. Hyperparameters are
selected by training-only 3-fold CV; sigmoid calibration also uses training
rows only, and the saved holdout is reserved for final evaluation. It does not
use `application_test.csv` or save applicant-level predictions. Age and gender
are optional form inputs. CL-026's fairness results apply to the existing
full-input models, not these compact candidates; audit them before deployment.
On the saved holdout, compact standard ROC-AUC/average precision were
0.69099/0.17515, versus 0.75892/0.25122 for the 120-input baseline; compact
thin-file scores were 0.67650/0.16249, versus 0.70352/0.18401 for the
117-input baseline. These single-split results are exploratory, not independent
generalization evidence. The candidates are stored separately and are not
wired into the current API.
`src.ml.model_evaluation` fits logistic regression and XGBoost on training
rows and saves aggregate holdout metrics and confusion matrices.
`src.ml.model_artifacts` saves the standard XGBoost pipeline with metadata
and a SHA-256 manifest, then verifies a reloaded copy against a fixed probe.
If a thin-file artifact already exists, the script preserves it only when its
source/split provenance and checksum are verified; otherwise it stops with an
error instead of silently replacing the shared manifest or metadata.
`src.ml.thin_file` tunes and evaluates XGBoost without the three EXT_SOURCE
features, compares it with the standard model, and adds the thin-file artifact.
`src.ml.calibration` applies Platt/sigmoid calibration to both XGBoost variants
using out-of-fold predictions from the training partition only; it evaluates
the untouched holdout once and saves aggregate Brier scores, 10-bin expected
calibration error (ECE), and calibration curves under
`reports/calibration/v1/`. Calibration is reported honestly even where either
metric worsens.
`src.ml.threshold_analysis` sweeps calibrated standard and thin-file variants
on the untouched holdout across 99 thresholds and equal, 5x false-negative,
and 10x false-negative illustrative cost profiles. It saves aggregate threshold
metrics and cost curves under `reports/threshold_analysis/v1/`; these unit
costs are not real lending costs.
These scripts save no applicant-level predictions.

The API's `POST /score` endpoint supports either the standard or thin-file
variant. `POST /score/compare` returns both scores for one applicant; the
thin-file result excludes the three `EXT_SOURCE` features.
`POST /score/batch` scores 1–100 applicants per request using one selected
variant. A request with any invalid applicant fails as a whole; partial results
are not returned. Each score response includes the active model version from
the verified model metadata. The authenticated `POST /predict` endpoint
accepts the validated 14-field applicant form and scores a separate compact
research candidate (standard or thin-file); it does not replace the active
full-input models used by `/score`. Its fixed 0.5 threshold and probabilities
are for demonstration only. A request uses
`{"variant":"standard","applicant":{...}}` with the form fields and the
day-count values produced by the UI. Invalid fields return HTTP 422. `GET /models`
returns active model metadata,
aggregate evaluation metrics and calibration curves to Admins, Risk Managers
and Analysts. `GET /fairness` returns aggregate fairness group metrics and gap
summaries to Admins and Risk Managers only. Both endpoints verify that the
stored reports match the active model's source and split provenance.

## Frontend

The Next.js App Router application is in `frontend/`. From the project root,
install its pinned npm dependencies and start the development server:

```powershell
cd frontend
npm ci
npm run dev
```

Set `NEXT_PUBLIC_API_BASE_URL` in `frontend/.env.local` when the backend is not
running at `http://localhost:8000`. Authenticated pages include the dashboard,
model information, fairness, prediction history, cost and threshold settings,
batch scoring, and applicant scoring. The score page submits its validated
14-field form to `POST /predict`, displays the returned probability and
explanations, and shows an explicit backend-unavailable error when the API
cannot be reached. The synthetic sample is for demonstration only. The comparison view scores both compact variants on the same applicant. Display bands
are Low below 10%, Medium from 10% to below 50%, and High from 50%. The 10%
boundary is a research display choice. Both candidates remain research-only.

Batch templates use the selected active model's exact input schema; the browser
validates CSV files up to 5 MB and the API's 100-row limit before an explicit
scoring action. Invalid rows are excluded and reported, and downloaded CSV
values are protected against spreadsheet formula injection. The frontend keeps
access tokens in memory and uses the HttpOnly refresh cookie to restore
sessions; set `AUTH_COOKIE_SECURE=false` for local HTTP development.
The backend permits only explicit CORS origins through `CORS_ALLOWED_ORIGINS`
(defaulting to the localhost and 127.0.0.1 development origins); configure the
exact frontend origin or origins for deployment.
The fairness dashboard is restricted to Admins and Risk Managers; it compares
aggregate group rates and max-minus-min gaps at the fixed audit threshold.
These results are descriptive, not a fairness certification, and the dashboard
does not invent acceptable gap thresholds.
`src/lib/api-client.ts` accepts an access token from its caller, disables
response caching, and exposes consistent errors for 401, 403, 422, 429 and
server failures. It does not persist access tokens; callers are responsible
for handling session expiry and signing in again.

### Screenshots

The following captures show the signed-out local demo state. Authentication
screens and protected data pages are not photographed with real credentials or
applicant records.

![CreditLens dashboard](docs/screenshots/dashboard-signed-out.png)

![CreditLens batch scoring page](docs/screenshots/batch-signed-out.png)

For a role-aware demonstration sequence, follow
[docs/end-to-end-demo.md](docs/end-to-end-demo.md). It distinguishes live flows
from the remaining 14-field API and lower-risk-band blockers.

## Database

The database schema supports SQLite for local development and PostgreSQL for
production. SQLite is the default (`sqlite:///./creditlens.db`); set
`DATABASE_URL` to use another database. Apply schema migrations from the
project root with:

```powershell
alembic upgrade head
```

The schema includes users, applications, predictions, batch jobs, versioned
settings, model versions, hashed API keys and audit logs. Application records
retain only an applicant hash, not the applicant feature values. Successful
single, compare and batch scoring requests save prediction results, model
versions and ownership metadata. Authentication adds `refresh_sessions`
(hashed tokens) and `login_throttles` (HMAC-hashed account/IP identifiers);
passwords and raw refresh tokens are never stored.

## Authentication and authorization

The authentication API provides `POST /auth/login`, `POST /auth/refresh`,
`POST /auth/logout`, `POST /auth/change-password` and `GET /auth/me`. Passwords
are hashed with Argon2id; password creation/change rejects weak or common
passwords. Access tokens are HS256-signed and expire after 15 minutes. Refresh
tokens are random, stored only as hashes, rotated on refresh and revoked on
logout or password change. The HttpOnly refresh cookie uses `SameSite=Strict`
and `Secure` by default.

Set `AUTH_JWT_SECRET` to a high-entropy secret of at least 32 characters using
the deployment's secret manager. `AUTH_COOKIE_SECURE=false` is only for local
HTTP development; keep it enabled over HTTPS. Failed logins are limited to
five per account and source IP in a 15-minute window, followed by a 15-minute
lockout. There is no public registration. Bootstrap the initial administrator
after applying migrations by securely setting `ADMIN_EMAIL` and
`ADMIN_INITIAL_PASSWORD`, then running
`python -m backend.app.security.bootstrap_admin`. The initial password must be
changed after login.

Administrators can provision accounts through `POST /admin/users`, list and
filter them through `GET /admin/users`, and change roles or active status with
`PATCH /admin/users/{user_id}`. Account creation requires a strong temporary
password and forces the user to change it at first sign-in. Administrators
cannot demote or deactivate their own account. Deactivation revokes the user's
refresh sessions and active API keys; reactivation does not restore revoked
keys.

CL-061 enforces the documented role matrix on every API route and rejects routes
that lack an explicit access policy. Risk Managers and Analysts may use
`POST /score`, `POST /score/compare` and `POST /score/batch`; Administrators
cannot score applicants. All three account roles can use `/auth/me` and change
their password. A forced first-login password change blocks normal protected
API use until the password is changed. Health and authentication-session routes
are explicit public exceptions; refresh still requires a valid refresh cookie.
The interactive API documentation and OpenAPI schema require an authenticated
account.
The current user role is loaded from the database for each authenticated
request, so role changes apply immediately rather than waiting for token expiry.

## API keys and rate limits

Risk Managers and Analysts can create, list and revoke their own API keys.
Admins can list or revoke any key. Keys are generated with 32 bytes of entropy,
shown only in the creation response, returned with `Cache-Control: no-store`,
and stored only as SHA-256 hashes. Use the `X-API-Key` request header; keys in
URLs are not accepted. The `score` scope permits `/score` and
`/score/compare`; the `batch` scope permits `/score/batch` and
`/score/schema`. API keys cannot use key-management or other protected routes.

Authenticated API requests are limited to 120 per source IP per minute. API
keys are additionally limited to 60 requests per minute, 30 per minute for
scoring and comparison, and 10 per minute for batch scoring. Limits use
database-backed atomic fixed-window counters shared across SQLite/PostgreSQL
workers and return HTTP 429 with `Retry-After`. Login failures retain their
separate account/IP lockout policy.

## Admin screens

The Admin navigation entry is visible only to signed-in administrators. The
`/admin/users` page provisions accounts, filters the user list, changes roles,
and deactivates or reactivates accounts. `/admin/api-keys` lists key metadata
and owners and allows an Admin to revoke any key; key secrets are never
available from this page and Admins cannot create scoring keys for others.
`/admin/audit-logs` is read-only and supports actor/action filters.

## Audit logs

`GET /admin/audit-logs` is a read-only, Admin-only endpoint with pagination and
optional user/action filters. The backend records successful and failed
sign-ins, user creation/activation/deactivation and role changes, cost-setting
changes, API-key creation/revocation, and successful or failed batch scoring.
Entries include the actor ID when known, action, target, source IP and
non-applicant event details; passwords, login email addresses and applicant
feature values are not stored in audit details. API-key revocations caused by
account deactivation are also audited. Audit records cannot be edited through
the application.

## Prediction history

`GET /predictions` provides paginated history with ID search and date, model
variant, source and binary-outcome filters. `GET /predictions/{id}` returns a
prediction and its reason codes. Analysts can access only their own records;
Risk Managers can review all records; Admins are denied access to applicant
history. Requests for another Analyst's prediction or batch return the same
generic 404 response as a missing record. `GET /batch/{id}` applies the same
owner check and returns the job summary and its recorded predictions.

History records retain a SHA-256 applicant hash, not the submitted feature
values. Risk-band filtering remains deferred until the product defines a
lower band cut-off; the API does not invent one.

## Docker Compose

Docker Compose provides PostgreSQL, the FastAPI API, and the production-built
Next.js frontend:

```powershell
Copy-Item .env.example .env
# Replace POSTGRES_PASSWORD and AUTH_JWT_SECRET with deployment secrets.
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
Invoke-RestMethod http://localhost:3000/api/health
```

The API container applies Alembic migrations before starting Uvicorn. The
browser UI is available at `http://localhost:3000`, and the API at
`http://localhost:8000`. Compose routes browser requests through the same-origin `/api` proxy.

## Automated quality checks

GitHub Actions runs migration checks, all backend tests, frontend lint and
frontend production build on pushes and pull requests through
`.github/workflows/quality.yml`. Locally, run:

```powershell
alembic upgrade head
alembic check
python -m pytest backend/tests -q
Set-Location frontend
npm run lint
npm run build
```

## Cost and threshold settings

`GET /settings/cost` is available to all account roles. `PUT /settings/cost`
is Risk-Manager-only and accepts a positive finite `cost_ratio` (missed-default
cost relative to lost-good-customer cost) and a `threshold` between 0 and 1.
Each update creates a new immutable setting version. The latest threshold is
applied to subsequent single, compare and batch scores and recorded with each
prediction.

Until a setting is saved, the API reports version 0 with a 5:1 illustrative
cost ratio and the scoring default threshold of 0.5. These are research/demo
defaults, not real lending costs. The ratio is stored as the Risk Manager's
cost preference; changing it does not automatically optimize a threshold from
holdout data. `GET /settings/cost/analysis?variant=standard|thin_file` is
available to all account roles and returns provenance-checked aggregate
confusion counts from the saved holdout sweep; it does not expose
applicant-level predictions. The CL-046 screen explores illustrative unit cost
per applicant across the threshold grid and lets Risk Managers save a threshold
and cost ratio. It does not recommend an optimal threshold or convert the unit
cost assumptions to real financial costs. Compact-form bands use the fixed display policy above. Keep the API private
until the remaining controls and deployment security are complete.

## Model files

Only project-built model artifacts should be loaded. Never use a model file
from an untrusted source. Model files, shared metadata and checksums are saved
under `models/v1/`; the active pipelines are calibrated by the CL-017 script.
The evaluation summaries are in `reports/model_selection/v1/`. CL-027
candidate artifacts are separate under `models/app_input/v1/`, with aggregate
evaluation and provenance reports under `reports/app_input_model/v1/`. The form endpoint loads this separate family. The compact audit is in
`reports/application_ablations/v1/`.

## Research using the Home Credit dataset

These papers describe work using the Home Credit data:

1. Z. Qiu, Y. Li, P. Ni, and G. Li, "Credit Risk Scoring Analysis Based on
   Machine Learning Models," 2019 6th International Conference on Information
   Science and Control Engineering (ICISCE), pp. 220-224, 2019.
   [doi:10.1109/ICISCE48695.2019.00052](https://doi.org/10.1109/ICISCE48695.2019.00052).
   Its abstract identifies the Kaggle Home Credit Default Risk dataset.
2. H. Mahmudi, R. Bhargava, and R. K. K. Das, "Evaluation of Gradient Boosting
   Algorithms on Balanced Home Credit Default Risk," 2022 International
   Conference on Trends in Quantum Computing and Emerging Business Technologies,
   pp. 1-6, 2022.
   [doi:10.1109/TQCEBT54229.2022.10041584](https://doi.org/10.1109/TQCEBT54229.2022.10041584).
3. S. Yang, Z. Huang, W. Xiao, and X. Shen, "Interpretable Credit Default
   Prediction with Ensemble Learning and SHAP," arXiv:2505.20815, 2025.
   [arXiv:2505.20815](https://arxiv.org/abs/2505.20815).
   The paper's abstract identifies the Home Credit dataset.

The bibliographic records and abstracts were checked using Crossref, OpenAlex
and arXiv. Google Scholar search results could not be retrieved in this session
because the site required request verification. The Crossref, OpenAlex and
arXiv checks establish CL-004's literature-validation basis, but a final paper
submission can add a manual Google Scholar citation check if required by the
course. These references establish prior use of the dataset, not the local
files' row or column counts; those are checked in CL-002.

## Research paper draft

The source-linked research draft is [paper/draft.md](paper/draft.md). It uses
saved tables, metrics and figures under `reports/` and the bibliography entries
in `paper/references.bib`. The reference validation status is documented in
[paper/references-check.md](paper/references-check.md). The draft remains subject
to venue formatting, discussion and final proofread tickets.
The final review checklist is [paper/final-review.md](paper/final-review.md).

## Application-only experiments and demo evidence

Run `python -m src.ml.application_ablations` from the repository root with the pinned
dependencies and approved training CSV. The script checks the source, split and model
checksums. It fits the single-feature rule and the removal model on the original
training partition. The unlabeled application test file is unnecessary for evaluation.

- [Holdout results](reports/application_ablations/v1/results.json)
- [Compact group rates](reports/application_ablations/v1/compact_group_rates.csv) and [group gaps](reports/application_ablations/v1/compact_group_gaps.csv)
- [Local scoring screenshot](docs/screenshots/applicant-comparison.png)
- [Compose and deployment evidence](docs/verification.md)
- [GitHub Pages demo](https://hayat-ishfaq.github.io/Home-Credit/)

The Pages export serves the interface at the repository base path and displays its
offline status. Authenticated scoring runs locally and through Docker Compose.
Quality workflow runs attach Compose status, proxy health and a browser screenshot.
