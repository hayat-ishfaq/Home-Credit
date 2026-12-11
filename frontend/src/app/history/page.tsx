"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { ApiError, apiRequest } from "@/lib/api-client";
import type {
  PredictionHistoryItem,
  PredictionHistoryPage,
} from "@/lib/history-types";

type HistoryFilters = {
  query: string;
  variant: string;
  prediction: string;
  source: string;
  createdFrom: string;
  createdTo: string;
};

const emptyFilters: HistoryFilters = {
  query: "",
  variant: "",
  prediction: "",
  source: "",
  createdFrom: "",
  createdTo: "",
};

const percentFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 1,
});
const dateFormatter = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

function formatPrediction(prediction: 0 | 1): string {
  return prediction === 1
    ? "Flagged at decision threshold"
    : "Below threshold (no lower risk band defined)";
}

function getLoadError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return "Prediction history could not be loaded. Check the API connection and try again.";
}

export default function HistoryPage() {
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [history, setHistory] = useState<PredictionHistoryPage | null>(null);
  const [filters, setFilters] = useState<HistoryFilters>(emptyFilters);
  const [draftFilters, setDraftFilters] =
    useState<HistoryFilters>(emptyFilters);
  const [page, setPage] = useState(1);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [filterError, setFilterError] = useState("");
  const [retryNumber, setRetryNumber] = useState(0);

  const canViewHistory =
    user?.role === "analyst" || user?.role === "risk_manager";

  useEffect(() => {
    const token = accessToken ?? "";
    if (!token || !canViewHistory || user?.must_change_password) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadHistory() {
      setIsLoading(true);
      setError("");

      const params = new URLSearchParams({
        page: String(page),
        page_size: "20",
      });
      if (filters.query.trim()) params.set("query", filters.query.trim());
      if (filters.variant) params.set("variant", filters.variant);
      if (filters.prediction) params.set("prediction", filters.prediction);
      if (filters.source) params.set("source", filters.source);
      if (filters.createdFrom) {
        params.set("created_from", `${filters.createdFrom}T00:00:00Z`);
      }
      if (filters.createdTo) {
        params.set("created_to", `${filters.createdTo}T23:59:59.999Z`);
      }

      try {
        let response: PredictionHistoryPage;
        try {
          response = await apiRequest<PredictionHistoryPage>(
            `/predictions?${params.toString()}`,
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
          setHistory(response);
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

    void loadHistory();
    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    canViewHistory,
    filters,
    page,
    refreshSession,
    retryNumber,
    user?.must_change_password,
  ]);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (
      draftFilters.createdFrom &&
      draftFilters.createdTo &&
      draftFilters.createdFrom > draftFilters.createdTo
    ) {
      setFilterError("The start date must be on or before the end date.");
      return;
    }
    setFilterError("");
    setPage(1);
    setFilters({ ...draftFilters });
  }

  function clearFilters() {
    setDraftFilters(emptyFilters);
    setFilters(emptyFilters);
    setFilterError("");
    setPage(1);
  }

  function updateDraft(name: keyof HistoryFilters, value: string) {
    setDraftFilters((current) => ({ ...current, [name]: value }));
    setFilterError("");
  }

  const totalPages = Math.max(1, history?.total_pages ?? 1);

  return (
    <div className="history-page">
      <header className="page-heading">
        <p className="eyebrow">YOUR WORKSPACE</p>
        <h1>Prediction history</h1>
        <p>
          Search and review saved prediction summaries. Applicant inputs are
          not included in this history view.
        </p>
      </header>

      {!hasMounted || isAuthLoading ? (
        <section className="model-message" role="status">
          Checking your session…
        </section>
      ) : !user ? (
        <section className="model-message" aria-labelledby="history-signin-title">
          <h2 id="history-signin-title">Sign in to view prediction history</h2>
          <p>Use the Sign in control in the workspace header to continue.</p>
        </section>
      ) : user.must_change_password ? (
        <section
          className="model-message"
          aria-labelledby="history-password-title"
        >
          <h2 id="history-password-title">Password change required</h2>
          <p>
            Change your initial password using the account control in the
            workspace header before viewing protected information.
          </p>
        </section>
      ) : !canViewHistory ? (
        <section className="model-message" aria-labelledby="history-access-title">
          <h2 id="history-access-title">History access is restricted</h2>
          <p>
            Prediction history is available to Analysts and Risk Managers.
          </p>
        </section>
      ) : (
        <>
          <section
            aria-labelledby="history-filters-title"
            className="model-information-card"
          >
            <div className="section-heading">
              <div>
                <p className="eyebrow">FIND A RECORD</p>
                <h2 id="history-filters-title">Search and filters</h2>
              </div>
              <p>Dates are interpreted as UTC.</p>
            </div>
            <form className="history-filter-form" onSubmit={applyFilters}>
              <div className="history-filter-grid">
                <label className="history-filter-field">
                  <span>Prediction ID</span>
                  <input
                    autoComplete="off"
                    maxLength={64}
                    onChange={(event) =>
                      updateDraft("query", event.currentTarget.value)
                    }
                    placeholder="Search by ID"
                    value={draftFilters.query}
                  />
                </label>
                <label className="history-filter-field">
                  <span>Model variant</span>
                  <select
                    onChange={(event) =>
                      updateDraft("variant", event.currentTarget.value)
                    }
                    value={draftFilters.variant}
                  >
                    <option value="">All variants</option>
                    <option value="standard">Standard</option>
                    <option value="thin_file">Thin-file</option>
                  </select>
                </label>
                <label className="history-filter-field">
                  <span>Prediction</span>
                  <select
                    onChange={(event) =>
                      updateDraft("prediction", event.currentTarget.value)
                    }
                    value={draftFilters.prediction}
                  >
                    <option value="">All predictions</option>
                    <option value="1">Flagged at threshold</option>
                    <option value="0">Below threshold</option>
                  </select>
                </label>
                <label className="history-filter-field">
                  <span>Source</span>
                  <select
                    onChange={(event) =>
                      updateDraft("source", event.currentTarget.value)
                    }
                    value={draftFilters.source}
                  >
                    <option value="">All sources</option>
                    <option value="single">Single</option>
                    <option value="compare">Compare</option>
                    <option value="batch">Batch</option>
                  </select>
                </label>
                <label className="history-filter-field">
                  <span>From date (UTC)</span>
                  <input
                    onChange={(event) =>
                      updateDraft("createdFrom", event.currentTarget.value)
                    }
                    type="date"
                    value={draftFilters.createdFrom}
                  />
                </label>
                <label className="history-filter-field">
                  <span>To date (UTC)</span>
                  <input
                    onChange={(event) =>
                      updateDraft("createdTo", event.currentTarget.value)
                    }
                    type="date"
                    value={draftFilters.createdTo}
                  />
                </label>
              </div>
              {filterError && (
                <p className="history-filter-error" role="alert">
                  {filterError}
                </p>
              )}
              <div className="history-filter-actions">
                <button className="button button-primary" type="submit">
                  Apply filters
                </button>
                <button
                  className="button button-secondary"
                  onClick={clearFilters}
                  type="button"
                >
                  Clear filters
                </button>
              </div>
            </form>
          </section>

          {isLoading ? (
            <section className="model-message" role="status">
              Loading prediction history…
            </section>
          ) : error ? (
            <section
              className="model-message model-message-error"
              role="alert"
            >
              <h2>Prediction history is unavailable</h2>
              <p>{error}</p>
              <button
                className="button button-secondary"
                onClick={() => setRetryNumber((count) => count + 1)}
                type="button"
              >
                Try again
              </button>
            </section>
          ) : history ? (
            <section
              aria-labelledby="history-results-title"
              className="model-information-card"
            >
              <div className="section-heading">
                <div>
                  <p className="eyebrow">SAVED RECORDS</p>
                  <h2 id="history-results-title">History results</h2>
                </div>
                <p>{history.total} record(s)</p>
              </div>
              {history.items.length === 0 ? (
                <div className="history-empty-state">
                  <h3>No matching predictions</h3>
                  <p>
                    Try changing or clearing the filters. New predictions will
                    appear here after they are saved.
                  </p>
                </div>
              ) : (
                <>
                  <div className="table-scroll">
                    <table className="history-table">
                      <thead>
                        <tr>
                          <th scope="col">Created (UTC)</th>
                          <th scope="col">Prediction ID</th>
                          <th scope="col">Source</th>
                          <th scope="col">Variant</th>
                          <th scope="col">Default probability</th>
                          <th scope="col">Outcome</th>
                          <th scope="col">Model version</th>
                        </tr>
                      </thead>
                      <tbody>
                        {history.items.map((item: PredictionHistoryItem) => (
                          <tr key={item.id}>
                            <td>{dateFormatter.format(new Date(item.created_at))}</td>
                            <td>
                              <Link
                                className="history-record-link"
                                href={`/history/detail?id=${item.id}`}
                              >
                                {item.id}
                              </Link>
                            </td>
                            <td>{item.source}</td>
                            <td>
                              {item.variant === "thin_file"
                                ? "Thin-file"
                                : "Standard"}
                            </td>
                            <td>
                              {percentFormatter.format(item.default_probability)}
                            </td>
                            <td>{formatPrediction(item.prediction)}</td>
                            <td>{item.version}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <nav aria-label="History pages" className="history-pagination">
                    <button
                      className="button button-secondary"
                      disabled={page <= 1 || isLoading}
                      onClick={() => setPage((current) => current - 1)}
                      type="button"
                    >
                      Previous
                    </button>
                    <span aria-live="polite">
                      Page {page} of {totalPages}
                    </span>
                    <button
                      className="button button-secondary"
                      disabled={page >= totalPages || isLoading}
                      onClick={() => setPage((current) => current + 1)}
                      type="button"
                    >
                      Next
                    </button>
                  </nav>
                </>
              )}
            </section>
          ) : null}
        </>
      )}
    </div>
  );
}
