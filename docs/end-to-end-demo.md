# CreditLens End-to-End Demo Script

## Purpose

Use this script for a local demonstration. Use only synthetic or approved test
data. CreditLens is decision support for research and is not a lending decision
system.

## Before the demo

1. Apply migrations:

   ```powershell
   alembic upgrade head
   ```

2. Start the API:

   ```powershell
   python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
   ```

3. Start the frontend in a second terminal:

   ```powershell
   Set-Location frontend
   npm run dev
   ```

4. Verify `http://127.0.0.1:8000/health` reports `{"status":"ok","service":"creditlens-api"}`.
5. Open `http://127.0.0.1:3000`.

## 1. Sign in and role access

1. Open the account control in the top-right.
2. Sign in with an active Administrator, Risk Manager, or Analyst account.
3. A first-login account must change its temporary password before protected
   pages become available.
4. Confirm that the navigation and page state match the account role:
   - Administrators: Admin screens, model information, fairness and cost settings.
   - Risk Managers: scoring, history, fairness and cost/threshold settings.
   - Analysts: scoring and their own prediction history.

## 2. Model and applicant scoring

1. Open **Score applicant**.
2. Use the synthetic sample or enter only synthetic/approved test values.
3. Review required, optional and invalid-field behavior.
4. Submit the sample. The UI sends the 14 form fields to `POST /predict` and
   displays the actual backend probability and SHAP reasons.
5. Explain that this is a separate compact research candidate, not the active
   full-input model. Its holdout ROC-AUC/average precision were 0.691/0.175,
   compared with 0.759/0.251 for the full-input model, and its separate fairness
   audit found low recall across groups. Do not use the output for real lending decisions.
6. If the API is stopped, confirm that the page shows an explicit backend-
   unavailable error instead of a score.

The API boundary is `POST /predict` with an Analyst or Risk Manager bearer
token (or an API key with the `score` scope). The JSON body contains `variant`
(`standard` or `thin_file`) and an `applicant` object with the 14 form fields.
The backend validates categories, ranges, and unexpected fields, then returns
the default probability, fixed 0.5 research threshold, model version, and
explanation reasons. The request and response are visible in the browser's
network panel and are not fabricated by the frontend.

## 3. Thin-file mode

1. `POST /predict` accepts `standard` and `thin_file` form-candidate variants.
2. Select Thin-file to disable the external score. Select Compare both modes
   to view both probabilities, reasons and the percentage-point difference.
3. `POST /score/compare` remains reserved for the active full-input models.

## 4. Batch scoring

1. Sign in as an Analyst or Risk Manager.
2. Open **Batch scoring**.
3. Download the exact active-model CSV template.
4. Upload a synthetic CSV.
5. Confirm that schema, UTF-8, size and formula-injection controls are
   validated before the explicit scoring action.
6. Start scoring and review the aligned result rows.
7. Download the result CSV and explain that invalid rows are reported and
   excluded.

Do not use real personal information. The browser sends applicant values only
for the explicit scoring action.

## 5. Cost and threshold settings

1. Sign in as a Risk Manager.
2. Open **Cost & threshold**.
3. Review the standard and thin-file threshold sweeps.
4. Explain that the 5:1 and 0.5 values are illustrative research defaults until
   the organization supplies real unit costs and a lower risk-band cut-off.
5. As a Risk Manager, optionally save a cost ratio and threshold.
6. Confirm that later scores use the saved threshold.

Do not describe the displayed cost curve or threshold as a real lending
recommendation.

## 6. Admin oversight

1. Sign in as an Administrator.
2. Open **Admin**.
3. Create a synthetic user with a temporary password and review forced
   first-login password change.
4. Review account role/status controls.
5. Open **API keys** and confirm key metadata or revoke a test key.
6. Open **Audit log** and verify user, role, key, settings, sign-in and batch
   events.

Do not display a real password or API key in screenshots or logs.

## 7. Closeout

Summarize that the demo is a research demonstrator: model files are
checksum-verified, public data is used, applicant feature values are not retained
as the API's primary applicant history, and lower risk bands or real-world
threshold decisions are not fabricated.
