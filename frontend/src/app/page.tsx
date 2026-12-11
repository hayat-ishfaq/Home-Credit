"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { ApiError, apiRequest } from "@/lib/api-client";
import type { PredictionHistoryPage } from "@/lib/history-types";
import type { ModelInformation } from "@/lib/model-info-types";

type CostSettings = {
  cost_ratio: number;
  threshold: number;
  version: number;
  updated_at: string | null;
  updated_by_user_id: string | null;
};

const shortcuts = [
  {
    number: "01",
    title: "Score an applicant",
    description: "Estimate default risk and review the factors behind the score.",
    href: "/score",
    action: "Open scoring",
  },
  {
    number: "02",
    title: "Compare modes",
    description: "Compare standard and thin-file model results for one applicant.",
    href: "/score/compare",
    action: "Compare models",
  },
  {
    number: "03",
    title: "Upload a batch",
    description: "Score a CSV file and review its processing status.",
    href: "/batch",
    action: "Open batch scoring",
  },
];

const percentFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 1,
});
const dateFormatter = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

function getLoadError(resource: string, error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return `${resource} could not be loaded. Check the API connection and try again.`;
}

function getPredictionLabel(prediction: 0 | 1): string {
  return prediction === 1
    ? "Flagged at threshold"
    : "Below threshold (no lower band defined)";
}

export default function Home() {
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [modelInfo, setModelInfo] = useState<ModelInformation | null>(null);
  const [settings, setSettings] = useState<CostSettings | null>(null);
  const [recentHistory, setRecentHistory] =
    useState<PredictionHistoryPage | null>(null);
  const [modelLoading, setModelLoading] = useState(false);
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [modelError, setModelError] = useState("");
  const [settingsError, setSettingsError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [retryNumber, setRetryNumber] = useState(0);

  const canViewHistory =
    user?.role === "analyst" || user?.role === "risk_manager";

  useEffect(() => {
    const token = accessToken ?? "";
    if (!token || user?.must_change_password) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadResource<T>(
      path: string,
      resource: string,
      onLoading: () => void,
      onLoaded: (value: T) => void,
      onError: (message: string) => void,
      onSettled: () => void,
    ) {
      onLoading();
      onError("");
      try {
        let response: T;
        try {
          response = await apiRequest<T>(path, {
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
          onLoaded(response);
        }
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          onError(getLoadError(resource, requestError));
        }
      } finally {
        if (active) {
          onSettled();
        }
      }
    }

    void loadResource<ModelInformation>(
      "/models",
      "Active model information",
      () => setModelLoading(true),
      setModelInfo,
      setModelError,
      () => setModelLoading(false),
    );
    void loadResource<CostSettings>(
      "/settings/cost",
      "Decision threshold",
      () => setSettingsLoading(true),
      setSettings,
      setSettingsError,
      () => setSettingsLoading(false),
    );

    if (canViewHistory) {
      void loadResource<PredictionHistoryPage>(
        "/predictions?page=1&page_size=5",
        "Recent predictions",
        () => setHistoryLoading(true),
        setRecentHistory,
        setHistoryError,
        () => setHistoryLoading(false),
      );
    }

    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    canViewHistory,
    refreshSession,
    retryNumber,
    user?.must_change_password,
  ]);

  function retryDashboard() {
    setRetryNumber((count) => count + 1);
  }

  return (
    <div className="dashboard">
      <section className="welcome-panel" aria-labelledby="welcome-title">
        <p className="eyebrow">HOME CREDIT DEFAULT-RISK RESEARCH</p>
        <h1 id="welcome-title">Make risk easier to understand.</h1>
        <p className="welcome-copy">
          Explore calibrated risk estimates with clear explanations. CreditLens
          is a research demonstrator, not a lending decision system.
        </p>
        <Link className="button button-primary" href="/score">
          Score an applicant
          <span aria-hidden="true">→</span>
        </Link>
      </section>

      <section className="section-block" aria-labelledby="shortcuts-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">GET STARTED</p>
            <h2 id="shortcuts-title">Choose a workflow</h2>
          </div>
          <p>Use sample or synthetic data only.</p>
        </div>
        <div className="shortcut-grid">
          {shortcuts.map((shortcut) => (
            <Link
              className="shortcut-card"
              href={shortcut.href}
              key={shortcut.href}
            >
              <span className="shortcut-number">{shortcut.number}</span>
              <h3>{shortcut.title}</h3>
              <p>{shortcut.description}</p>
              <span className="text-link">
                {shortcut.action}
                <span aria-hidden="true"> →</span>
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section
        aria-labelledby="configuration-title"
        className="dashboard-configuration"
      >
        <div className="section-heading">
          <div>
            <p className="eyebrow">CURRENT CONFIGURATION</p>
            <h2 id="configuration-title">Active model and threshold</h2>
          </div>
          <p>Read from authenticated API settings.</p>
        </div>
        {!hasMounted || isAuthLoading ? (
          <p className="dashboard-message" role="status">
            Checking your session…
          </p>
        ) : !user ? (
          <p className="dashboard-message">
            Sign in to view the active model and decision threshold.
          </p>
        ) : user.must_change_password ? (
          <p className="dashboard-message">
            Change your initial password before viewing protected information.
          </p>
        ) : (
          <div className="dashboard-info-grid">
            <section
              aria-labelledby="dashboard-model-title"
              className="dashboard-info-card"
            >
              <p className="eyebrow">ACTIVE MODEL</p>
              <h3 id="dashboard-model-title">
                {modelLoading
                  ? "Loading model…"
                  : modelError
                    ? "Model unavailable"
                    : modelInfo?.version ?? "Model information unavailable"}
              </h3>
              {modelError ? (
                <>
                  <p className="dashboard-widget-error" role="alert">
                    {modelError}
                  </p>
                  <button
                    className="text-button"
                    onClick={retryDashboard}
                    type="button"
                  >
                    Try again
                  </button>
                </>
              ) : (
                <p>
                  {modelLoading
                    ? "Loading verified model metadata."
                    : modelInfo
                      ? `${modelInfo.calibration_method} calibration · ${modelInfo.dataset}`
                      : "No active model information was returned."}
                </p>
              )}
              <Link className="text-link" href="/models">
                Model information <span aria-hidden="true">→</span>
              </Link>
            </section>

            <section
              aria-labelledby="dashboard-threshold-title"
              className="dashboard-info-card"
            >
              <p className="eyebrow">DECISION THRESHOLD</p>
              <h3 id="dashboard-threshold-title">
                {settingsLoading
                  ? "Loading threshold…"
                  : settingsError
                    ? "Threshold unavailable"
                    : settings
                      ? percentFormatter.format(settings.threshold)
                      : "Settings unavailable"}
              </h3>
              {settingsError ? (
                <>
                  <p className="dashboard-widget-error" role="alert">
                    {settingsError}
                  </p>
                  <button
                    className="text-button"
                    onClick={retryDashboard}
                    type="button"
                  >
                    Try again
                  </button>
                </>
              ) : (
                <p>
                  {settingsLoading
                    ? "Loading current versioned settings."
                    : settings
                      ? `Settings version ${settings.version}. This research threshold is not a lending policy.`
                      : "No threshold setting was returned."}
                </p>
              )}
              <Link className="text-link" href="/settings/cost">
                Cost &amp; threshold settings <span aria-hidden="true">→</span>
              </Link>
            </section>
          </div>
        )}
      </section>

      <section className="activity-panel" aria-labelledby="activity-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">YOUR WORKSPACE</p>
            <h2 id="activity-title">Recent predictions</h2>
          </div>
          {canViewHistory && (
            <Link className="text-link" href="/history">
              View history <span aria-hidden="true">→</span>
            </Link>
          )}
        </div>
        {!hasMounted || isAuthLoading ? (
          <div className="empty-state" role="status">
            <span className="empty-state-mark" aria-hidden="true">
              …
            </span>
            <div>
              <h3>Checking your session</h3>
              <p>Recent predictions will appear when your account is ready.</p>
            </div>
          </div>
        ) : !user ? (
          <div className="empty-state">
            <span className="empty-state-mark" aria-hidden="true">
              —
            </span>
            <div>
              <h3>Sign in to view saved predictions</h3>
              <p>
                Prediction history is private and is not shown to signed-out
                visitors.
              </p>
            </div>
          </div>
        ) : user.must_change_password ? (
          <div className="empty-state">
            <span className="empty-state-mark" aria-hidden="true">
              —
            </span>
            <div>
              <h3>Password change required</h3>
              <p>Change your initial password to access prediction history.</p>
            </div>
          </div>
        ) : !canViewHistory ? (
          <div className="empty-state">
            <span className="empty-state-mark" aria-hidden="true">
              —
            </span>
            <div>
              <h3>History access is restricted</h3>
              <p>
                Recent predictions are available to Analysts and Risk Managers.
              </p>
            </div>
          </div>
        ) : historyLoading ? (
          <div className="empty-state" role="status">
            <span className="empty-state-mark" aria-hidden="true">
              …
            </span>
            <div>
              <h3>Loading recent predictions</h3>
              <p>Retrieving your role-scoped prediction history.</p>
            </div>
          </div>
        ) : historyError ? (
          <div className="empty-state">
            <span className="empty-state-mark" aria-hidden="true">
              !
            </span>
            <div>
              <h3>Recent predictions are unavailable</h3>
              <p className="dashboard-widget-error" role="alert">
                {historyError}
              </p>
              <button
                className="text-button"
                onClick={retryDashboard}
                type="button"
              >
                Try again
              </button>
            </div>
          </div>
        ) : recentHistory?.items.length ? (
          <ul className="dashboard-prediction-list">
            {recentHistory.items.map((item) => (
              <li className="dashboard-prediction-item" key={item.id}>
                <div>
                  <p>{dateFormatter.format(new Date(item.created_at))} UTC</p>
                  <strong>
                    {item.variant === "thin_file" ? "Thin-file" : "Standard"}{" "}
                    · {percentFormatter.format(item.default_probability)}
                  </strong>
                  <span>{getPredictionLabel(item.prediction)}</span>
                </div>
                <Link
                  aria-label={`View prediction ${item.id}`}
                  className="text-link"
                  href={`/history/detail?id=${item.id}`}
                >
                  View details <span aria-hidden="true">→</span>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <div className="empty-state">
            <span className="empty-state-mark" aria-hidden="true">
              —
            </span>
            <div>
              <h3>No predictions yet</h3>
              <p>
                Score a synthetic applicant to start building your history.
              </p>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
