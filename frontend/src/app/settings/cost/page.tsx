"use client";

import { useEffect, useState, type FormEvent } from "react";
import { ThresholdCostChart } from "@/components/threshold-cost-chart";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { ApiError, apiRequest } from "@/lib/api-client";
import type { CostThresholdAnalysis } from "@/lib/cost-analysis-types";

type CostSettings = {
  cost_ratio: number;
  threshold: number;
  version: number;
  updated_by_user_id: string | null;
  updated_at: string | null;
};

type ModelVariant = CostThresholdAnalysis["variant"];

const percentFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 2,
});
const costFormatter = new Intl.NumberFormat("en", {
  maximumFractionDigits: 3,
});
const countFormatter = new Intl.NumberFormat("en");

function getErrorMessage(error: unknown, resource: string): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return `${resource} could not be loaded. Check the API connection and try again.`;
}

function formatUpdatedAt(value: string | null): string {
  if (!value) {
    return "Using the default settings; no saved changes yet.";
  }
  return `Last saved ${new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(new Date(value))} UTC.`;
}

export default function CostSettingsPage() {
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [settings, setSettings] = useState<CostSettings | null>(null);
  const [analysis, setAnalysis] = useState<CostThresholdAnalysis | null>(null);
  const [threshold, setThreshold] = useState<number | null>(null);
  const [costRatio, setCostRatio] = useState("");
  const [variant, setVariant] = useState<ModelVariant>("standard");
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [settingsError, setSettingsError] = useState("");
  const [analysisError, setAnalysisError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [saveNotice, setSaveNotice] = useState("");
  const [retryNumber, setRetryNumber] = useState(0);

  const canView = ["admin", "risk_manager", "analyst"].includes(
    user?.role ?? "",
  );
  const canSave = user?.role === "risk_manager";

  useEffect(() => {
    const token = accessToken ?? "";
    if (!token || !canView || user?.must_change_password) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadSettings() {
      setSettingsLoading(true);
      setSettingsError("");
      try {
        let response: CostSettings;
        try {
          response = await apiRequest<CostSettings>("/settings/cost", {
            accessToken: token,
            signal: controller.signal,
          });
        } catch (requestError) {
          if (
            !(requestError instanceof ApiError) ||
            requestError.status !== 401
          ) {
            throw requestError;
          }
          await refreshSession();
          return;
        }
        if (active) {
          setSettings(response);
          setThreshold(response.threshold);
          setCostRatio(String(response.cost_ratio));
        }
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          setSettingsError(getErrorMessage(requestError, "Cost settings"));
        }
      } finally {
        if (active) {
          setSettingsLoading(false);
        }
      }
    }

    void loadSettings();
    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    canView,
    refreshSession,
    retryNumber,
    user?.must_change_password,
  ]);

  useEffect(() => {
    const token = accessToken ?? "";
    if (!token || !canView || user?.must_change_password) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadAnalysis() {
      setAnalysisLoading(true);
      setAnalysisError("");
      try {
        let response: CostThresholdAnalysis;
        try {
          response = await apiRequest<CostThresholdAnalysis>(
            `/settings/cost/analysis?variant=${variant}`,
            { accessToken: token, signal: controller.signal },
          );
        } catch (requestError) {
          if (
            !(requestError instanceof ApiError) ||
            requestError.status !== 401
          ) {
            throw requestError;
          }
          await refreshSession();
          return;
        }
        if (active) {
          setAnalysis(response);
        }
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          setAnalysisError(getErrorMessage(requestError, "Threshold analysis"));
        }
      } finally {
        if (active) {
          setAnalysisLoading(false);
        }
      }
    }

    void loadAnalysis();
    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    canView,
    refreshSession,
    retryNumber,
    user?.must_change_password,
    variant,
  ]);

  const ratioValue = Number(costRatio);
  const validCostRatio =
    costRatio.trim() !== "" &&
    Number.isFinite(ratioValue) &&
    ratioValue > 0;
  const selectedPoint =
    threshold === null
      ? undefined
      : analysis?.points.find(
          (point) => Math.abs(point.threshold - threshold) < 1e-8,
        );
  const totalIllustrativeCost =
    selectedPoint && validCostRatio
      ? selectedPoint.fp + selectedPoint.fn * ratioValue
      : null;
  const costPerApplicant =
    totalIllustrativeCost !== null && analysis
      ? totalIllustrativeCost / analysis.holdout_rows
      : null;

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaveError("");
    setSaveNotice("");
    if (!canSave) {
      return;
    }
    if (threshold === null || !validCostRatio) {
      setSaveError("Enter a positive finite cost ratio before saving.");
      return;
    }

    const token = accessToken ?? "";
    if (!token) {
      setSaveError("Sign in again before saving settings.");
      return;
    }

    setSaving(true);
    try {
      const response = await apiRequest<CostSettings>("/settings/cost", {
        method: "PUT",
        accessToken: token,
        body: JSON.stringify({
          cost_ratio: ratioValue,
          threshold,
        }),
      });
      setSettings(response);
      setThreshold(response.threshold);
      setCostRatio(String(response.cost_ratio));
      setSaveNotice(
        `Saved as settings version ${response.version}. The new threshold applies to future scores; existing predictions keep their saved threshold.`,
      );
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        try {
          await refreshSession();
          setSaveError("Your session was refreshed. Review and save again.");
        } catch (refreshError) {
          setSaveError(getErrorMessage(refreshError, "Saving settings"));
        }
      } else {
        setSaveError(getErrorMessage(error, "Saving settings"));
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="cost-settings-page">
      <header className="page-heading">
        <p className="eyebrow">MODEL OPERATIONS</p>
        <h1>Cost and threshold</h1>
        <p>
          Explore how the decision threshold changes aggregate holdout costs and
          confusion counts for each model variant.
        </p>
      </header>

      {!hasMounted || isAuthLoading ? (
        <section className="model-message" role="status">
          Checking your session…
        </section>
      ) : !user ? (
        <section className="model-message" aria-labelledby="cost-signin-title">
          <h2 id="cost-signin-title">Sign in to view cost settings</h2>
          <p>Use the Sign in control in the workspace header to continue.</p>
        </section>
      ) : user.must_change_password ? (
        <section
          className="model-message"
          aria-labelledby="cost-password-title"
        >
          <h2 id="cost-password-title">Password change required</h2>
          <p>
            Change your initial password using the account control in the
            workspace header before viewing protected settings.
          </p>
        </section>
      ) : !canView ? (
        <section className="model-message" aria-labelledby="cost-access-title">
          <h2 id="cost-access-title">Settings access is restricted</h2>
          <p>Your account cannot view these cost and threshold settings.</p>
        </section>
      ) : settingsLoading && !settings ? (
        <section className="model-message" role="status">
          Loading current cost settings…
        </section>
      ) : settingsError ? (
        <section className="model-message model-message-error" role="alert">
          <h2>Cost settings are unavailable</h2>
          <p>{settingsError}</p>
          <button
            className="button button-secondary"
            onClick={() => setRetryNumber((count) => count + 1)}
            type="button"
          >
            Try again
          </button>
        </section>
      ) : settings ? (
        <>
          <form
            aria-labelledby="cost-controls-title"
            className="model-information-card cost-controls"
            onSubmit={saveSettings}
          >
            <div className="section-heading">
              <div>
                <p className="eyebrow">VERSION {settings.version}</p>
                <h2 id="cost-controls-title">Decision settings</h2>
              </div>
              <p>{formatUpdatedAt(settings.updated_at)}</p>
            </div>

            <div className="cost-control-grid">
              <div className="cost-control-field">
                <label htmlFor="threshold-range">
                  Decision threshold{" "}
                  <strong>
                    {threshold === null
                      ? "Unavailable"
                      : percentFormatter.format(threshold)}
                  </strong>
                </label>
                <input
                  aria-describedby="threshold-help"
                  id="threshold-range"
                  max="1"
                  min="0"
                  onChange={(event) => {
                    setThreshold(Number(event.currentTarget.value));
                    setSaveError("");
                    setSaveNotice("");
                  }}
                  step="0.01"
                  type="range"
                  value={threshold ?? settings.threshold}
                />
                <p id="threshold-help">
                  The slider changes the threshold used for future scores when
                  saved. The saved holdout sweep covers 0.01–0.99 in 0.01
                  increments.
                </p>
              </div>
              <div className="cost-control-field">
                <label htmlFor="cost-ratio">
                  False-negative cost ratio
                </label>
                <input
                  aria-describedby="cost-ratio-help"
                  id="cost-ratio"
                  min="0.000001"
                  onChange={(event) => {
                    setCostRatio(event.currentTarget.value);
                    setSaveError("");
                    setSaveNotice("");
                  }}
                  step="any"
                  type="number"
                  value={costRatio}
                />
                <p id="cost-ratio-help">
                  Illustrative false-negative cost relative to a
                  false-positive cost of 1 unit; this is not a real-world
                  financial cost.
                </p>
              </div>
              <label className="cost-variant-picker" htmlFor="cost-variant">
                Model variant
                <select
                  id="cost-variant"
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

            {canSave ? (
              <div className="cost-save-actions">
                <button
                  className="button button-primary"
                  disabled={
                    saving ||
                    !validCostRatio ||
                    threshold === null ||
                    settingsLoading
                  }
                  type="submit"
                >
                  {saving ? "Saving…" : "Save settings"}
                </button>
              </div>
            ) : (
              <p className="cost-read-only-note">
                You can explore thresholds, but only a Risk Manager can save
                settings.
              </p>
            )}
            {saveError && (
              <p className="cost-error" role="alert">
                {saveError}
              </p>
            )}
            {saveNotice && (
              <p className="cost-success" role="status">
                {saveNotice}
              </p>
            )}
          </form>

          {analysisLoading ? (
            <section className="model-message" role="status">
              Loading aggregate holdout threshold analysis…
            </section>
          ) : analysisError ? (
            <section className="model-message model-message-error" role="alert">
              <h2>Threshold analysis is unavailable</h2>
              <p>{analysisError}</p>
              <button
                className="button button-secondary"
                onClick={() => setRetryNumber((count) => count + 1)}
                type="button"
              >
                Try again
              </button>
            </section>
          ) : analysis ? (
            <>
              <section
                aria-labelledby="expected-cost-title"
                className="model-information-card"
              >
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">AGGREGATE HOLDOUT ESTIMATE</p>
                    <h2 id="expected-cost-title">Illustrative expected cost</h2>
                  </div>
                  <p>
                    {countFormatter.format(analysis.holdout_rows)} holdout rows
                  </p>
                </div>
                {costPerApplicant !== null &&
                Number.isFinite(costPerApplicant) &&
                totalIllustrativeCost !== null &&
                selectedPoint ? (
                  <>
                    <dl className="cost-summary-grid">
                      <div>
                        <dt>Cost per applicant</dt>
                        <dd>{costFormatter.format(costPerApplicant)}</dd>
                      </div>
                      <div>
                        <dt>Total illustrative cost</dt>
                        <dd>{costFormatter.format(totalIllustrativeCost)}</dd>
                      </div>
                      <div>
                        <dt>Threshold</dt>
                        <dd>{percentFormatter.format(selectedPoint.threshold)}</dd>
                      </div>
                    </dl>
                    <p className="cost-assumption-note">
                      {analysis.cost_assumption} These aggregate estimates
                      describe one saved holdout evaluation; they are not
                      applicant-level predictions or lending recommendations.
                    </p>
                  </>
                ) : (
                  <p className="cost-assumption-note">
                    The selected threshold or cost ratio has no valid matching
                    estimate. Choose a sweep threshold from 0.01 to 0.99 in
                    0.01 increments and enter a positive finite cost ratio.
                  </p>
                )}
              </section>

              <section
                aria-labelledby="confusion-matrix-title"
                className="model-information-card"
              >
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">SELECTED THRESHOLD</p>
                    <h2 id="confusion-matrix-title">
                      Aggregate confusion matrix
                    </h2>
                  </div>
                  <p>Model variant: {variant === "thin_file" ? "Thin-file" : "Standard"}</p>
                </div>
                {selectedPoint ? (
                  <div className="table-scroll">
                    <table className="cost-confusion-table">
                      <caption>
                        Counts on {countFormatter.format(analysis.holdout_rows)}{" "}
                        held-out applications at threshold{" "}
                        {percentFormatter.format(selectedPoint.threshold)}.
                      </caption>
                      <thead>
                        <tr>
                          <th scope="col">Actual / predicted</th>
                          <th scope="col">Not flagged</th>
                          <th scope="col">Flagged as default</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          <th scope="row">Actual non-default</th>
                          <td>{countFormatter.format(selectedPoint.tn)}</td>
                          <td>{countFormatter.format(selectedPoint.fp)}</td>
                        </tr>
                        <tr>
                          <th scope="row">Actual default</th>
                          <td>{countFormatter.format(selectedPoint.fn)}</td>
                          <td>{countFormatter.format(selectedPoint.tp)}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="cost-assumption-note">
                    No confusion matrix is available for this exact threshold
                    in the saved 0.01-increment sweep.
                  </p>
                )}
              </section>

              <section
                aria-labelledby="cost-curve-title"
                className="model-information-card"
              >
                <div className="section-heading">
                  <div>
                    <p className="eyebrow">THRESHOLD SENSITIVITY</p>
                    <h2 id="cost-curve-title">Cost curve</h2>
                  </div>
                  <p>False-negative ratio: {validCostRatio ? costRatio : "Invalid"}</p>
                </div>
                {validCostRatio ? (
                  <ThresholdCostChart
                    analysis={analysis}
                    costRatio={ratioValue}
                    threshold={threshold ?? settings.threshold}
                  />
                ) : (
                  <p className="cost-error" role="alert">
                    Enter a positive finite cost ratio to view the cost curve.
                  </p>
                )}
              </section>
            </>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
