"use client";

import { useEffect, useState } from "react";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { FairnessRateChart } from "@/components/fairness-rate-chart";
import { ApiError, apiRequest } from "@/lib/api-client";
import {
  fairnessGroupLabel,
  type FairnessInformation,
  type FairnessMetric,
  type FairnessModelVariant,
  type SensitiveAttribute,
} from "@/lib/fairness-types";

const ageBandOrder = ["<25", "25-34", "35-44", "45-54", "55-64", "65+"];
const genderOrder = ["F", "M", "XNA"];
const metricLabels: Record<FairnessMetric, string> = {
  approval_rate: "Approval rate",
  tpr: "True positive rate (TPR)",
  fpr: "False positive rate (FPR)",
};
const metricDescriptions: Record<FairnessMetric, string> = {
  approval_rate: "Share of the group not flagged as default at the audit threshold.",
  tpr: "Share of actual defaults flagged as default.",
  fpr: "Share of actual non-defaults flagged as default.",
};
const numberFormatter = new Intl.NumberFormat("en");
const percentFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 2,
});

function formatRate(rate: number | null): string {
  return rate === null ? "Not calculated" : percentFormatter.format(rate);
}

function formatGap(gap: number): string {
  return `${(gap * 100).toFixed(2)} percentage points`;
}

function formatGapDifference(difference: number | null): string {
  if (difference === null) return "Not reported";
  const formatted = (difference * 100).toFixed(2);
  return `${difference > 0 ? "+" : ""}${formatted} pp`;
}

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
  return "Fairness information could not be loaded. Check the API connection and try again.";
}

export default function FairnessPage() {
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [fairnessInfo, setFairnessInfo] =
    useState<FairnessInformation | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [attribute, setAttribute] = useState<SensitiveAttribute>("gender");
  const [modelVariant, setModelVariant] =
    useState<FairnessModelVariant>("with_sensitive_features");
  const [metric, setMetric] = useState<FairnessMetric>("approval_rate");
  const [retryNumber, setRetryNumber] = useState(0);

  const canViewFairness = user?.role === "admin" || user?.role === "risk_manager";

  useEffect(() => {
    const token = accessToken ?? "";
    if (!token || !canViewFairness || user?.must_change_password) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadFairness() {
      setIsLoading(true);
      setError("");
      try {
        let response: FairnessInformation;
        try {
          response = await apiRequest<FairnessInformation>("/fairness", {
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
          setFairnessInfo(response);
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

    void loadFairness();
    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    canViewFairness,
    refreshSession,
    retryNumber,
    user?.must_change_password,
  ]);

  const selectedGroups = fairnessInfo?.group_metrics
    .filter(
      (group) =>
        group.sensitive_attribute === attribute &&
        group.model_variant === modelVariant,
    )
    .sort((left, right) => {
      const order = attribute === "gender" ? genderOrder : ageBandOrder;
      return order.indexOf(left.group) - order.indexOf(right.group);
    });
  const selectedGaps = fairnessInfo?.gap_summaries.filter(
    (gap) =>
      gap.sensitive_attribute === attribute &&
      gap.model_variant === modelVariant,
  );
  const excludedGroups = [
    ...new Set(selectedGaps?.flatMap((gap) => gap.excluded_groups) ?? []),
  ];

  return (
    <div className="fairness-page">
      <header className="page-heading">
        <p className="eyebrow">MODEL GOVERNANCE</p>
        <h1>Fairness audit</h1>
        <p>
          Compare aggregate model rates across gender and age groups on the
          saved holdout set.
        </p>
      </header>

      {!hasMounted || isAuthLoading ? (
        <section className="model-message" role="status">
          Checking your session…
        </section>
      ) : !user ? (
        <section className="model-message" aria-labelledby="fairness-signin-title">
          <h2 id="fairness-signin-title">Sign in to view the fairness audit</h2>
          <p>
            This aggregate audit is restricted to Admins and Risk Managers.
            Sign in using the workspace header to continue.
          </p>
        </section>
      ) : !canViewFairness ? (
        <section className="model-message model-message-error" role="alert">
          <h2>Access restricted</h2>
          <p>
            The fairness audit is available only to Admins and Risk Managers.
          </p>
        </section>
      ) : user.must_change_password ? (
        <section className="model-message" aria-labelledby="fairness-password-title">
          <h2 id="fairness-password-title">Password change required</h2>
          <p>
            Change your initial password using the account control in the
            workspace header before viewing protected information.
          </p>
        </section>
      ) : isLoading ? (
        <section className="model-message" role="status">
          Loading verified fairness reports…
        </section>
      ) : error ? (
        <section className="model-message model-message-error" role="alert">
          <h2>Fairness information is unavailable</h2>
          <p>{error}</p>
          <button
            className="button button-secondary"
            onClick={() => setRetryNumber((count) => count + 1)}
            type="button"
          >
            Try again
          </button>
        </section>
      ) : fairnessInfo && selectedGroups && selectedGaps ? (
        <>
          <section
            aria-labelledby="fairness-audit-metadata-title"
            className="model-information-card fairness-summary-card"
          >
            <div className="model-card-heading">
              <div>
                <p className="eyebrow">AGGREGATE AUDIT</p>
                <h2 id="fairness-audit-metadata-title">Evaluation context</h2>
              </div>
              <span className="model-status">Verified report</span>
            </div>
            <dl className="model-meta-grid fairness-meta-grid">
              <div>
                <dt>Audit date (UTC)</dt>
                <dd>{formatDate(fairnessInfo.audited_at_utc)}</dd>
              </div>
              <div>
                <dt>Holdout population</dt>
                <dd>{numberFormatter.format(fairnessInfo.holdout_row_count)}</dd>
              </div>
              <div>
                <dt>Fixed threshold</dt>
                <dd>{percentFormatter.format(fairnessInfo.threshold)}</dd>
              </div>
              <div>
                <dt>Minimum group size for gaps</dt>
                <dd>{numberFormatter.format(fairnessInfo.minimum_group_size_for_gap)}</dd>
              </div>
            </dl>
            <p className="fairness-threshold-note">
              {fairnessInfo.threshold_source}
            </p>
          </section>

          <section
            aria-labelledby="fairness-results-title"
            className="model-information-card"
          >
            <div className="section-heading fairness-section-heading">
              <div>
                <p className="eyebrow">GROUP COMPARISON</p>
                <h2 id="fairness-results-title">Rates by group</h2>
              </div>
              <p>All values are aggregate; no applicant records are shown.</p>
            </div>

            <div className="fairness-filters">
              <label>
                <span>Sensitive attribute</span>
                <select
                  onChange={(event) => {
                    if (
                      event.currentTarget.value === "gender" ||
                      event.currentTarget.value === "age_band"
                    ) {
                      setAttribute(event.currentTarget.value);
                    }
                  }}
                  value={attribute}
                >
                  <option value="gender">Gender</option>
                  <option value="age_band">Age band</option>
                </select>
              </label>
              <label>
                <span>Model variant</span>
                <select
                  onChange={(event) => {
                    if (
                      event.currentTarget.value === "with_sensitive_features" ||
                      event.currentTarget.value === "without_sensitive_features"
                    ) {
                      setModelVariant(event.currentTarget.value);
                    }
                  }}
                  value={modelVariant}
                >
                  <option value="with_sensitive_features">
                    With sensitive features
                  </option>
                  <option value="without_sensitive_features">
                    Without sensitive features
                  </option>
                </select>
              </label>
              <label>
                <span>Chart metric</span>
                <select
                  onChange={(event) => {
                    if (
                      event.currentTarget.value === "approval_rate" ||
                      event.currentTarget.value === "tpr" ||
                      event.currentTarget.value === "fpr"
                    ) {
                      setMetric(event.currentTarget.value);
                    }
                  }}
                  value={metric}
                >
                  <option value="approval_rate">Approval rate</option>
                  <option value="tpr">True positive rate (TPR)</option>
                  <option value="fpr">False positive rate (FPR)</option>
                </select>
              </label>
            </div>

            <div className="fairness-selected-context">
              <p>
                <strong>
                  {modelVariant === "with_sensitive_features"
                    ? "With sensitive features"
                    : "Without sensitive features"}
                </strong>
                {" · "}
                {attribute === "gender" ? "Gender groups" : "Age bands"}
              </p>
              <p>{metricDescriptions[metric]}</p>
            </div>

            {selectedGroups.length === 0 ? (
              <p className="model-metrics-note" role="status">
                No group rates are available for this selection.
              </p>
            ) : (
              <>
                <FairnessRateChart
                  attribute={attribute}
                  groups={selectedGroups}
                  metric={metric}
                />
                <div className="table-scroll">
                  <table className="model-metrics-table fairness-group-table">
                    <caption>
                      Group counts and rates for the selected model variant
                    </caption>
                    <thead>
                      <tr>
                        <th scope="col">Group</th>
                        <th scope="col">Applicants</th>
                        <th scope="col">Actual defaults</th>
                        <th scope="col">Approval rate</th>
                        <th scope="col">TPR</th>
                        <th scope="col">FPR</th>
                        <th scope="col">Gap summary</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedGroups.map((group) => (
                        <tr key={group.group}>
                          <th scope="row">
                            {fairnessGroupLabel(attribute, group.group)}
                          </th>
                          <td>{numberFormatter.format(group.applicant_count)}</td>
                          <td>
                            {numberFormatter.format(group.actual_default_count)}
                          </td>
                          <td>{formatRate(group.approval_rate)}</td>
                          <td>{formatRate(group.tpr)}</td>
                          <td>{formatRate(group.fpr)}</td>
                          <td>
                            {group.applicant_count <
                            fairnessInfo.minimum_group_size_for_gap
                              ? `Below n=${fairnessInfo.minimum_group_size_for_gap}`
                              : "Meets minimum n"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}

            <div className="fairness-gap-block">
              <h3>Max–min gaps</h3>
              {selectedGaps.length === 0 ? (
                <p className="model-metrics-note" role="status">
                  No gap summaries are available for this selection.
                </p>
              ) : (
                <>
                  <div className="table-scroll">
                    <table className="model-metrics-table fairness-gap-table">
                      <caption>
                        Reported max-minus-min differences for eligible groups
                      </caption>
                      <thead>
                        <tr>
                          <th scope="col">Metric</th>
                          <th scope="col">Gap</th>
                          <th scope="col">Minimum group</th>
                          <th scope="col">Maximum group</th>
                          <th scope="col">Eligible groups</th>
                          <th scope="col">Excluded groups</th>
                          <th scope="col">Gap delta*</th>
                        </tr>
                      </thead>
                      <tbody>
                        {selectedGaps.map((gap) => (
                          <tr key={gap.metric}>
                            <th scope="row">{metricLabels[gap.metric]}</th>
                            <td>{formatGap(gap.gap_max_minus_min)}</td>
                            <td>
                              {gap.minimum_group} · {formatRate(gap.minimum_rate)}
                            </td>
                            <td>
                              {gap.maximum_group} · {formatRate(gap.maximum_rate)}
                            </td>
                            <td>{gap.eligible_group_count}</td>
                            <td>
                              {gap.excluded_groups.length
                                ? gap.excluded_groups.join(", ")
                                : "None"}
                            </td>
                            <td>
                              {formatGapDifference(gap.gap_without_minus_with)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="model-metrics-note">
                    * Gap delta is reported as without-sensitive minus
                    with-sensitive. A negative value means the gap was smaller
                    in the without-sensitive comparison; it does not establish
                    fairness or causation.
                  </p>
                </>
              )}
              {excludedGroups.length > 0 && (
                <p className="fairness-excluded-note">
                  Excluded from the reported gap calculations because group
                  size is below the predeclared minimum:{" "}
                  {excludedGroups.join(", ")}. These groups remain visible in
                  the group table.
                </p>
              )}
            </div>
          </section>

          <section
            aria-labelledby="fairness-interpretation-title"
            className="model-limits-card"
          >
            <p className="eyebrow">INTERPRETATION</p>
            <h2 id="fairness-interpretation-title">Read with care</h2>
            <p className="fairness-interpretation">
              {fairnessInfo.interpretation_note}
            </p>
            <p className="fairness-interpretation">
              The audit compares descriptive rates at one fixed threshold.
              Differences can be affected by group size and the dataset; the
              dashboard does not set acceptable thresholds, rank groups, or
              determine legal compliance.
            </p>
          </section>
        </>
      ) : null}
    </div>
  );
}
