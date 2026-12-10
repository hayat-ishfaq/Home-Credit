"use client";

import { useEffect, useState } from "react";
import { CalibrationChart } from "@/components/calibration-chart";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { ApiError, apiRequest } from "@/lib/api-client";
import type {
  ModelInformation,
  ModelVariant,
} from "@/lib/model-info-types";

const percentFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 2,
});
const decimalFormatter = new Intl.NumberFormat("en", {
  maximumFractionDigits: 4,
});
const rowFormatter = new Intl.NumberFormat("en");
const modelVariants: ModelVariant[] = ["standard", "thin_file"];

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeZone: "UTC",
  }).format(new Date(value));
}

function getLoadError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return "Model information could not be loaded. Check the API connection and try again.";
}

export default function ModelInformationPage() {
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [modelInfo, setModelInfo] = useState<ModelInformation | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [variant, setVariant] = useState<ModelVariant>("standard");
  const [retryNumber, setRetryNumber] = useState(0);

  useEffect(() => {
    const token = accessToken ?? "";
    if (!token || user?.must_change_password) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadModelInfo() {
      setIsLoading(true);
      setError("");
      try {
        let response: ModelInformation;
        try {
          response = await apiRequest<ModelInformation>("/models", {
            accessToken: token,
            signal: controller.signal,
          });
        } catch (requestError) {
          if (!(requestError instanceof ApiError) || requestError.status !== 401) {
            throw requestError;
          }
          await refreshSession();
          return;
        }
        if (active) {
          setModelInfo(response);
        }
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          setError(getLoadError(requestError));
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    void loadModelInfo();
    return () => {
      active = false;
      controller.abort();
    };
  }, [accessToken, refreshSession, retryNumber, user?.must_change_password]);

  const selectedMetrics = modelInfo?.variants[variant];

  return (
    <div className="models-page">
      <header className="page-heading">
        <p className="eyebrow">MODEL GOVERNANCE</p>
        <h1>Model information</h1>
        <p>
          Review the active model version, aggregate evaluation metrics, and
          calibration performance.
        </p>
      </header>

      {!hasMounted || isAuthLoading ? (
        <section className="model-message" role="status">
          Checking your session…
        </section>
      ) : !user ? (
        <section className="model-message" aria-labelledby="models-signin-title">
          <h2 id="models-signin-title">Sign in to view model information</h2>
          <p>
            This page contains authenticated model information. Use the Sign in
            control in the workspace header to continue.
          </p>
        </section>
      ) : user.must_change_password ? (
        <section className="model-message" aria-labelledby="models-password-title">
          <h2 id="models-password-title">Password change required</h2>
          <p>
            Change your initial password using the account control in the
            workspace header before viewing protected information.
          </p>
        </section>
      ) : isLoading ? (
        <section className="model-message" role="status">
          Loading verified model reports…
        </section>
      ) : error ? (
        <section className="model-message model-message-error" role="alert">
          <h2>Model information is unavailable</h2>
          <p>{error}</p>
          <button
            className="button button-secondary"
            onClick={() => setRetryNumber((count) => count + 1)}
            type="button"
          >
            Try again
          </button>
        </section>
      ) : modelInfo && selectedMetrics ? (
        <>
          <section
            aria-labelledby="active-model-title"
            className="model-information-card"
          >
            <div className="model-card-heading">
              <div>
                <p className="eyebrow">ACTIVE VERSION</p>
                <h2 id="active-model-title">{modelInfo.version}</h2>
              </div>
              <span className="model-status">Verified metadata</span>
            </div>
            <dl className="model-meta-grid">
              <div>
                <dt>Created</dt>
                <dd>{formatDate(modelInfo.created_at_utc)}</dd>
              </div>
              <div>
                <dt>Training dataset</dt>
                <dd>{modelInfo.dataset}</dd>
              </div>
              <div>
                <dt>Calibration</dt>
                <dd>{modelInfo.calibration_method}</dd>
              </div>
              <div>
                <dt>Calibration fit</dt>
                <dd>
                  {rowFormatter.format(modelInfo.calibration_fit_rows)} rows ·{" "}
                  {modelInfo.calibration_cv_splits}-fold CV
                </dd>
              </div>
              <div>
                <dt>Untouched holdout</dt>
                <dd>{rowFormatter.format(modelInfo.holdout_rows)} rows</dd>
              </div>
            </dl>
          </section>

          <section
            aria-labelledby="metrics-title"
            className="model-information-card"
          >
            <div className="section-heading">
              <div>
                <p className="eyebrow">AGGREGATE EVALUATION</p>
                <h2 id="metrics-title">Variant metrics</h2>
              </div>
              <p>Reported on the saved holdout set.</p>
            </div>
            <div className="table-scroll">
              <table className="model-metrics-table">
                <thead>
                  <tr>
                    <th scope="col">Variant</th>
                    <th scope="col">Algorithm</th>
                    <th scope="col">Training rows</th>
                    <th scope="col">ROC-AUC</th>
                    <th scope="col">Average precision</th>
                    <th scope="col">KS</th>
                    <th scope="col">Brier score</th>
                  </tr>
                </thead>
                <tbody>
                  {modelVariants.map((modelVariant) => {
                    const metrics = modelInfo.variants[modelVariant];
                    return (
                      <tr key={modelVariant}>
                        <th scope="row">
                          {modelVariant === "thin_file" ? "Thin-file" : "Standard"}
                        </th>
                        <td>{metrics.algorithm}</td>
                        <td>{rowFormatter.format(metrics.training_rows)}</td>
                        <td>{percentFormatter.format(metrics.roc_auc)}</td>
                        <td>
                          {percentFormatter.format(metrics.pr_auc_average_precision)}
                        </td>
                        <td>{percentFormatter.format(metrics.ks_statistic)}</td>
                        <td>{decimalFormatter.format(metrics.brier_score)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="model-metrics-note">
              Average precision is prevalence-dependent; compare it in the
              context of this dataset and evaluation split.
            </p>
          </section>

          <section
            aria-labelledby="calibration-title"
            className="model-information-card"
          >
            <div className="section-heading calibration-heading">
              <div>
                <p className="eyebrow">PROBABILITY QUALITY</p>
                <h2 id="calibration-title">Calibration curve</h2>
              </div>
              <label className="variant-picker">
                <span>Model variant</span>
                <select
                  onChange={(event) => {
                    const selected = event.currentTarget.value;
                    if (selected === "standard" || selected === "thin_file") {
                      setVariant(selected);
                    }
                  }}
                  value={variant}
                >
                  <option value="standard">Standard</option>
                  <option value="thin_file">Thin-file</option>
                </select>
              </label>
            </div>
            <CalibrationChart
              points={modelInfo.calibration_curve}
              variant={variant}
            />
            <p className="model-metrics-note">
              Each point represents a probability bin; small bins can be
              statistically noisy. The curve is aggregate and does not show
              applicant-level predictions.
            </p>
          </section>

          <section
            aria-labelledby="known-limits-title"
            className="model-limits-card"
          >
            <p className="eyebrow">READ BEFORE USE</p>
            <h2 id="known-limits-title">Known limits</h2>
            <ul>
              <li>
                Evaluation metrics and calibration curves summarize one saved
                holdout split; they do not establish independent
                generalization.
              </li>
              <li>
                The active scoring API requires the full model input set. The
                separate 14-field applicant-form candidates are not integrated
                into scoring and have lower holdout performance.
              </li>
              <li>
                The current 0.5 decision threshold is illustrative. A lower
                risk-band cut-off has not been defined, so results below the
                threshold are not labeled Low or Medium.
              </li>
              <li>
                This research demonstrator uses public competition data. It is
                not validated or approved for real lending decisions.
              </li>
            </ul>
          </section>
        </>
      ) : null}
    </div>
  );
}
