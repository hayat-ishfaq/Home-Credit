"use client";

import { useEffect, useState, type ChangeEvent } from "react";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { ApiError, apiRequest } from "@/lib/api-client";
import {
  BatchCsvError,
  parseBatchCsv,
  serializeCsv,
  type BatchInputSchema,
  type ParsedBatchCsv,
} from "@/lib/batch-csv";
import type { ScoreResult } from "@/lib/score-types";

type BatchResponse = {
  results: ScoreResult[];
};

type ScoredRow = {
  recordNumber: number;
  result: ScoreResult;
};

const maxUploadBytes = 5 * 1024 * 1024;
const allowedContentTypes = new Set([
  "text/csv",
  "application/csv",
  "application/vnd.ms-excel",
  "text/plain",
]);
const percentFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 1,
});
const countFormatter = new Intl.NumberFormat("en");

function getErrorMessage(error: unknown, resource: string): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  return `${resource} failed. Check the API connection and try again.`;
}

function downloadCsv(filename: string, contents: string) {
  const blob = new Blob([contents], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export default function BatchPage() {
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [variant, setVariant] =
    useState<BatchInputSchema["variant"]>("standard");
  const [schema, setSchema] = useState<BatchInputSchema | null>(null);
  const [schemaLoading, setSchemaLoading] = useState(false);
  const [schemaError, setSchemaError] = useState("");
  const [fileName, setFileName] = useState("");
  const [fileError, setFileError] = useState("");
  const [parsed, setParsed] = useState<ParsedBatchCsv | null>(null);
  const [reading, setReading] = useState(false);
  const [scoring, setScoring] = useState(false);
  const [scoreError, setScoreError] = useState("");
  const [scoredRows, setScoredRows] = useState<ScoredRow[] | null>(null);
  const [retryNumber, setRetryNumber] = useState(0);

  const canScore =
    user?.role === "analyst" || user?.role === "risk_manager";
  const activeSchema = schema?.variant === variant ? schema : null;

  useEffect(() => {
    const token = accessToken ?? "";
    if (!token || !canScore || user?.must_change_password) {
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function loadSchema() {
      setSchemaLoading(true);
      setSchemaError("");
      try {
        let response: BatchInputSchema;
        try {
          response = await apiRequest<BatchInputSchema>(
            `/score/schema?variant=${variant}`,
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
          setSchema(response);
        }
      } catch (requestError) {
        if (active && !controller.signal.aborted) {
          setSchemaError(getErrorMessage(requestError, "CSV template"));
        }
      } finally {
        if (active) {
          setSchemaLoading(false);
        }
      }
    }

    void loadSchema();
    return () => {
      active = false;
      controller.abort();
    };
  }, [
    accessToken,
    canScore,
    refreshSession,
    retryNumber,
    user?.must_change_password,
    variant,
  ]);

  function changeVariant(value: string) {
    if (value !== "standard" && value !== "thin_file") {
      return;
    }
    setVariant(value);
    setSchema(null);
    setFileName("");
    setFileError("");
    setParsed(null);
    setScoredRows(null);
    setScoreError("");
  }

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    input.value = "";
    setFileError("");
    setScoreError("");
    setFileName(file?.name ?? "");
    setParsed(null);
    setScoredRows(null);

    if (!file) {
      return;
    }
    if (!activeSchema) {
      setFileError("Wait for the active model template to load before uploading.");
      return;
    }
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setFileError("Choose a .csv file.");
      return;
    }
    if (file.type && !allowedContentTypes.has(file.type.toLowerCase())) {
      setFileError("The selected file does not have an accepted CSV content type.");
      return;
    }
    if (file.size > maxUploadBytes) {
      setFileError("The CSV exceeds the 5 MB upload limit.");
      return;
    }

    setReading(true);
    try {
      const contents = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      setParsed(parseBatchCsv(contents, activeSchema));
    } catch (error) {
      setFileError(
        error instanceof BatchCsvError
          ? error.message
          : "The file could not be read as valid UTF-8 CSV.",
      );
    } finally {
      setReading(false);
    }
  }

  async function scoreBatch() {
    if (
      !accessToken ||
      !canScore ||
      user?.must_change_password ||
      !activeSchema ||
      !parsed?.rows.length ||
      scoring
    ) {
      return;
    }
    setScoring(true);
    setScoreError("");
    setScoredRows(null);
    try {
      let response: BatchResponse;
      try {
        response = await apiRequest<BatchResponse>("/score/batch", {
          method: "POST",
          accessToken,
          body: JSON.stringify({
            variant,
            applicants: parsed.rows.map((row) => row.applicant),
          }),
        });
      } catch (requestError) {
        if (
          !(requestError instanceof ApiError) ||
          requestError.status !== 401
        ) {
          throw requestError;
        }
        await refreshSession();
        setScoreError("Your session was refreshed. Review the file and score again.");
        return;
      }
      if (response.results.length !== parsed.rows.length) {
        throw new Error(
          "The service returned a different number of results than submitted rows.",
        );
      }
      setScoredRows(
        response.results.map((result, index) => ({
          recordNumber: parsed.rows[index].recordNumber,
          result,
        })),
      );
    } catch (error) {
      setScoreError(getErrorMessage(error, "Batch scoring"));
    } finally {
      setScoring(false);
    }
  }

  function downloadTemplate() {
    if (!activeSchema) {
      return;
    }
    const template = serializeCsv(activeSchema.features, []);
    downloadCsv(`creditlens-${variant}-batch-template.csv`, template);
  }

  function downloadResults() {
    if (!parsed || !scoredRows) {
      return;
    }
    const resultsByRecord = new Map(
      scoredRows.map((row) => [row.recordNumber, row.result]),
    );
    const errorsByRecord = new Map(
      parsed.errors.map((row) => [row.recordNumber, row.message]),
    );
    const rows = Array.from({ length: parsed.totalRows }, (_, index) => {
      const recordNumber = index + 2;
      const result = resultsByRecord.get(recordNumber);
      const error = errorsByRecord.get(recordNumber);
      if (result) {
        return [
          recordNumber,
          "Scored",
          result.variant,
          result.default_probability,
          result.decision_threshold,
          result.prediction === 1
            ? "Flagged at threshold"
            : "Below threshold (no lower risk band defined)",
          result.model_version,
          "",
        ];
      }
      return [
        recordNumber,
        "Not scored",
        variant,
        "",
        "",
        "",
        "",
        error ?? "No result was returned for this record.",
      ];
    });
    const contents = serializeCsv(
      [
        "csv_record",
        "status",
        "variant",
        "default_probability",
        "decision_threshold",
        "prediction",
        "model_version",
        "error",
      ],
      rows,
    );
    downloadCsv(`creditlens-${variant}-batch-results.csv`, contents);
  }

  const completedRows = parsed?.rows.length ?? 0;
  const rejectedRows = parsed?.errors.length ?? 0;

  return (
    <div className="batch-page">
      <header className="page-heading">
        <p className="eyebrow">BATCH SCORING</p>
        <h1>Upload a batch</h1>
        <p>
          Upload synthetic or approved test data only. Do not upload real
          personal information.
        </p>
        <p className="integration-note">
          Applicant values are parsed in this browser and sent only when you
          start scoring. The API stores applicant hashes, not uploaded feature
          rows.
        </p>
      </header>

      {!hasMounted || isAuthLoading ? (
        <section className="model-message" role="status">
          Checking your session…
        </section>
      ) : !user ? (
        <section className="model-message" aria-labelledby="batch-signin-title">
          <h2 id="batch-signin-title">Sign in to score a batch</h2>
          <p>Use the Sign in control in the workspace header to continue.</p>
        </section>
      ) : user.must_change_password ? (
        <section
          className="model-message"
          aria-labelledby="batch-password-title"
        >
          <h2 id="batch-password-title">Password change required</h2>
          <p>
            Change your initial password using the account control in the
            workspace header before scoring a batch.
          </p>
        </section>
      ) : !canScore ? (
        <section className="model-message" aria-labelledby="batch-access-title">
          <h2 id="batch-access-title">Batch scoring is restricted</h2>
          <p>Only Analysts and Risk Managers can score batches.</p>
        </section>
      ) : schemaLoading && !activeSchema ? (
        <section className="model-message" role="status">
          Loading the active model input schema…
        </section>
      ) : schemaError ? (
        <section className="model-message model-message-error" role="alert">
          <h2>Batch template is unavailable</h2>
          <p>{schemaError}</p>
          <button
            className="button button-secondary"
            onClick={() => setRetryNumber((count) => count + 1)}
            type="button"
          >
            Try again
          </button>
        </section>
      ) : activeSchema ? (
        <>
          <section
            aria-labelledby="batch-upload-title"
            className="model-information-card batch-upload-card"
          >
            <div className="section-heading">
              <div>
                <p className="eyebrow">UPLOAD CHECKS</p>
                <h2 id="batch-upload-title">Prepare a CSV file</h2>
              </div>
              <p>Maximum {activeSchema.max_batch_size} data rows · 5 MB</p>
            </div>

            <div className="batch-options">
              <label className="batch-variant-picker" htmlFor="batch-variant">
                Model variant
                <select
                  id="batch-variant"
                  onChange={(event) => changeVariant(event.currentTarget.value)}
                  value={variant}
                >
                  <option value="standard">Standard</option>
                  <option value="thin_file">Thin-file</option>
                </select>
              </label>
              <button
                className="button button-secondary"
                onClick={downloadTemplate}
                type="button"
              >
                Download {variant === "thin_file" ? "thin-file" : "standard"}{" "}
                template
              </button>
            </div>

            <p className="batch-help">
              The template includes the exact active model columns. Leave
              unavailable values blank; do not add `SK_ID_CURR`, `TARGET`, or
              extra columns. Empty fields are sent as null.
            </p>

            <label className="batch-file-field" htmlFor="batch-file">
              <span>CSV file</span>
              <input
                accept=".csv,text/csv"
                disabled={!activeSchema || reading || scoring}
                id="batch-file"
                onChange={handleFileChange}
                type="file"
              />
            </label>
            {fileName && <p className="batch-file-name">Selected: {fileName}</p>}
            {fileError && (
              <p className="batch-error" role="alert">
                {fileError}
              </p>
            )}

            {reading && (
              <p className="batch-progress" role="status">
                Reading and validating the CSV in this browser…
              </p>
            )}
            {parsed && (
              <div className="batch-parse-summary" role="status">
                <strong>
                  {countFormatter.format(parsed.totalRows)} data record(s)
                  checked
                </strong>
                <span>
                  {countFormatter.format(completedRows)} ready to score
                </span>
                <span>{countFormatter.format(rejectedRows)} rejected</span>
                {rejectedRows > 0 && (
                  <p>
                    Invalid records are excluded from the API request; valid
                    records may still be scored.
                  </p>
                )}
              </div>
            )}

            {parsed && rejectedRows > 0 && (
              <div className="table-scroll">
                <table className="batch-errors-table">
                  <caption>CSV records rejected during local validation</caption>
                  <thead>
                    <tr>
                      <th scope="col">Record</th>
                      <th scope="col">Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {parsed.errors.map((error) => (
                      <tr key={error.recordNumber}>
                        <td>{error.recordNumber}</td>
                        <td>{error.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="batch-actions">
              <button
                className="button button-primary"
                disabled={!parsed?.rows.length || reading || scoring}
                onClick={() => void scoreBatch()}
                type="button"
              >
                {scoring
                  ? `Scoring ${countFormatter.format(completedRows)} record(s)…`
                  : `Score ${countFormatter.format(completedRows)} valid record(s)`}
              </button>
              {parsed && scoredRows && (
                <button
                  className="button button-secondary"
                  onClick={downloadResults}
                  type="button"
                >
                  Download results CSV
                </button>
              )}
            </div>
            {scoring && (
              <div className="batch-progress" role="status">
                <progress aria-label="Scoring batch" />
                <span>
                  Sending {countFormatter.format(completedRows)} valid
                  record(s) to the scoring API…
                </span>
              </div>
            )}
            {scoreError && (
              <p className="batch-error" role="alert">
                {scoreError}
              </p>
            )}
          </section>

          {scoredRows && parsed && (
            <section
              aria-labelledby="batch-results-title"
              className="model-information-card"
            >
              <div className="section-heading">
                <div>
                  <p className="eyebrow">SAVED RESULTS</p>
                  <h2 id="batch-results-title">Batch results</h2>
                </div>
                <p>
                  {countFormatter.format(scoredRows.length)} scored ·{" "}
                  {countFormatter.format(rejectedRows)} rejected
                </p>
              </div>
              <div className="table-scroll">
                <table className="batch-results-table">
                  <thead>
                    <tr>
                      <th scope="col">CSV record</th>
                      <th scope="col">Variant</th>
                      <th scope="col">Default probability</th>
                      <th scope="col">Threshold</th>
                      <th scope="col">Prediction</th>
                      <th scope="col">Model version</th>
                    </tr>
                  </thead>
                  <tbody>
                    {scoredRows.map(({ recordNumber, result }) => (
                      <tr key={recordNumber}>
                        <th scope="row">{recordNumber}</th>
                        <td>
                          {result.variant === "thin_file"
                            ? "Thin-file"
                            : "Standard"}
                        </td>
                        <td>
                          {percentFormatter.format(result.default_probability)}
                        </td>
                        <td>
                          {percentFormatter.format(result.decision_threshold)}
                        </td>
                        <td>
                          {result.prediction === 1
                            ? "Flagged at threshold"
                            : "Below threshold (no lower risk band defined)"}
                        </td>
                        <td>{result.model_version}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="batch-results-note">
                Predictions are saved to history. Applicant inputs are not
                displayed in this results table.
              </p>
            </section>
          )}
        </>
      ) : null}
    </div>
  );
}
