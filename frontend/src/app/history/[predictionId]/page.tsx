"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { ApiError, apiRequest } from "@/lib/api-client";
import type { PredictionHistoryDetail } from "@/lib/history-types";

const percentFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 1,
});
const contributionFormatter = new Intl.NumberFormat("en", {
  maximumFractionDigits: 4,
  signDisplay: "always",
});
const dateFormatter = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

function getLoadError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return "The prediction record could not be loaded. Check the API connection and try again.";
}

export default function HistoryDetailPage() {
  const { predictionId } = useParams<{ predictionId: string }>();
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [record, setRecord] = useState<PredictionHistoryDetail | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [retryNumber, setRetryNumber] = useState(0);

  const canViewHistory =
    user?.role === "analyst" || user?.role === "risk_manager";

  useEffect(() => {
    const token = accessToken ?? "";
    if (
      !token ||
      !predictionId ||
      !canViewHistory ||
      user?.must_change_password
    ) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadRecord() {
      setIsLoading(true);
      setError("");
      try {
        let response: PredictionHistoryDetail;
        try {
          response = await apiRequest<PredictionHistoryDetail>(
            `/predictions/${encodeURIComponent(predictionId)}`,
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
          setRecord(response);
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

    void loadRecord();
    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    canViewHistory,
    predictionId,
    refreshSession,
    retryNumber,
    user?.must_change_password,
  ]);

  return (
    <div className="history-page">
      <header className="page-heading">
        <p className="eyebrow">SAVED PREDICTION</p>
        <h1>Prediction details</h1>
        <p>Read-only summary of the saved prediction and its explanations.</p>
      </header>

      {!hasMounted || isAuthLoading ? (
        <section className="model-message" role="status">
          Checking your session…
        </section>
      ) : !user ? (
        <section className="model-message" aria-labelledby="detail-signin-title">
          <h2 id="detail-signin-title">Sign in to view prediction details</h2>
          <p>Use the Sign in control in the workspace header to continue.</p>
        </section>
      ) : user.must_change_password ? (
        <section
          className="model-message"
          aria-labelledby="detail-password-title"
        >
          <h2 id="detail-password-title">Password change required</h2>
          <p>
            Change your initial password using the account control in the
            workspace header before viewing protected information.
          </p>
        </section>
      ) : !canViewHistory ? (
        <section className="model-message" aria-labelledby="detail-access-title">
          <h2 id="detail-access-title">History access is restricted</h2>
          <p>
            Prediction history is available to Analysts and Risk Managers.
          </p>
        </section>
      ) : isLoading ? (
        <section className="model-message" role="status">
          Loading prediction details…
        </section>
      ) : error ? (
        <section className="model-message model-message-error" role="alert">
          <h2>Prediction details are unavailable</h2>
          <p>{error}</p>
          <button
            className="button button-secondary"
            onClick={() => setRetryNumber((count) => count + 1)}
            type="button"
          >
            Try again
          </button>
        </section>
      ) : record ? (
        <>
          <section className="model-information-card">
            <div className="model-card-heading">
              <div>
                <p className="eyebrow">PREDICTION ID</p>
                <h2 className="history-id-heading">{record.id}</h2>
              </div>
              <Link className="button button-secondary" href="/history">
                Back to history
              </Link>
            </div>
            <dl className="model-meta-grid history-detail-grid">
              <div>
                <dt>Created (UTC)</dt>
                <dd>{dateFormatter.format(new Date(record.created_at))}</dd>
              </div>
              <div>
                <dt>Source</dt>
                <dd>{record.source}</dd>
              </div>
              <div>
                <dt>Model variant</dt>
                <dd>
                  {record.variant === "thin_file" ? "Thin-file" : "Standard"}
                </dd>
              </div>
              <div>
                <dt>Model version</dt>
                <dd>{record.version}</dd>
              </div>
              <div>
                <dt>Default probability</dt>
                <dd>{percentFormatter.format(record.default_probability)}</dd>
              </div>
              <div>
                <dt>Decision threshold</dt>
                <dd>{percentFormatter.format(record.decision_threshold)}</dd>
              </div>
              <div>
                <dt>Prediction</dt>
                <dd>
                  {record.prediction === 1
                    ? "Flagged at decision threshold"
                    : "Below threshold (no lower risk band defined)"}
                </dd>
              </div>
            </dl>
            <p className="history-detail-note">
              This view contains prediction metadata only; applicant inputs are
              not returned by the history API. Results are not lending
              decisions.
            </p>
          </section>

          <section
            aria-labelledby="history-reasons-title"
            className="model-information-card"
          >
            <div className="section-heading">
              <div>
                <p className="eyebrow">EXPLANATION</p>
                <h2 id="history-reasons-title">Factors returned by the model</h2>
              </div>
              <p>Explains the model, not the real-world cause.</p>
            </div>
            {record.reasons.length === 0 ? (
              <p className="history-empty-state">
                No explanation data was saved for this prediction.
              </p>
            ) : (
              <ul className="history-reason-list">
                {record.reasons.map((reason) => (
                  <li key={reason.feature}>
                    <span>{reason.feature}</span>
                    <span>
                      {reason.effect === "increases_risk"
                        ? "Raises risk"
                        : "Lowers risk"}
                    </span>
                    <span>
                      Contribution {contributionFormatter.format(reason.shap_value)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
}
