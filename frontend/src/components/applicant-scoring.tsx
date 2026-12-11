"use client";

import { useRef, useState, type ChangeEvent } from "react";
import {
  applicantFieldGroups,
  emptyApplicantForm,
  sampleApplicantForm,
  toApplicantPayload,
  validateApplicantField,
  validateApplicantForm,
  type ApplicantField,
  type ApplicantFieldName,
  type ApplicantFormErrors,
  type ApplicantFormValues,
} from "@/lib/applicant-form";
import { useAuth, useHydrated } from "@/components/auth-provider";
import { ApiError } from "@/lib/api-client";
import { adminRequest } from "@/lib/admin-api";
import { ScoreResultPanel } from "@/components/score-result-panel";
import type { ScoreResult } from "@/lib/score-types";

export function ApplicantScoring({ compare = false }: { compare?: boolean }) {
  const [mode, setMode] = useState<ScoreResult["variant"] | "compare">(compare ? "compare" : "standard");
  const [comparison, setComparison] = useState<ScoreResult | null>(null);
  const {
    accessToken,
    user,
    isLoading: isAuthLoading,
    refreshSession,
  } = useAuth();
  const hasMounted = useHydrated();
  const [values, setValues] =
    useState<ApplicantFormValues>(emptyApplicantForm);
  const [errors, setErrors] = useState<ApplicantFormErrors>({});
  const [notice, setNotice] = useState("");
  const [scoreError, setScoreError] = useState("");
  const [result, setResult] = useState<ScoreResult | null>(null);
  const [isScoring, setIsScoring] = useState(false);
  const inputRefs = useRef<
    Partial<Record<ApplicantFieldName, HTMLInputElement | HTMLSelectElement>>
  >({});
  const canScore = user?.role === "risk_manager" || user?.role === "analyst";

  function updateField(
    name: ApplicantFieldName,
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement>,
  ) {
    const value = event.currentTarget.value;
    setValues((current) => ({ ...current, [name]: value }));
    setErrors((current) => ({ ...current, [name]: undefined }));
    setNotice("");
    setScoreError("");
    setResult(null);
    setComparison(null);
  }

  function handleBlur(name: ApplicantFieldName) {
    const error = validateApplicantField(name, values[name]);
    setErrors((current) => ({ ...current, [name]: error }));
  }

  function getScoreError(error: unknown): string {
    if (error instanceof ApiError) {
      const body = error.body;
      if (
        body &&
        typeof body === "object" &&
        "detail" in body &&
        typeof body.detail === "string"
      ) {
        return body.detail;
      }
      return error.message;
    }
    if (error instanceof TypeError) {
      return "The backend is unavailable. Check that the API is running, then try again.";
    }
    return "The prediction request could not be completed. Try again.";
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    setScoreError("");
    setResult(null);
    setComparison(null);
    const inputs = mode === "thin_file" ? { ...values, EXT_SOURCE_1: "" } : values;
    const nextErrors = validateApplicantForm(inputs);
    setErrors(nextErrors);
    const firstInvalidField = applicantFieldGroups
      .flatMap((group) => group.fields)
      .find((field) => nextErrors[field.name]);

    if (firstInvalidField) {
      requestAnimationFrame(() => inputRefs.current[firstInvalidField.name]?.focus());
      return;
    }

    if (!accessToken) {
      setScoreError("Sign in as an Analyst or Risk Manager to request a score.");
      return;
    }

    setIsScoring(true);
    try {
      const applicant = toApplicantPayload(inputs);
      if (mode === "compare") {
        const pair = await adminRequest<Record<ScoreResult["variant"], ScoreResult>>(
          "/predict/compare", accessToken, refreshSession,
          { method: "POST", body: JSON.stringify({ applicant }) },
        );
        setResult(pair.standard);
        setComparison(pair.thin_file);
        return;
      }
      const score = await adminRequest<ScoreResult>(
        "/predict",
        accessToken,
        refreshSession,
        {
          method: "POST",
          body: JSON.stringify({ variant: mode, applicant }),
        },
      );
      setResult(score);
    } catch (error) {
      setScoreError(getScoreError(error));
    } finally {
      setIsScoring(false);
    }
  }

  function resetForm() {
    setValues(emptyApplicantForm);
    setErrors({});
    setNotice("");
    setScoreError("");
    setResult(null);
    setComparison(null);
  }

  function loadSample() {
    setValues(sampleApplicantForm);
    setErrors({});
    setScoreError("");
    setResult(null);
    setComparison(null);
    setNotice("Synthetic sample loaded. Do not enter real personal information.");
  }

  function renderField(field: ApplicantField) {
    const error = errors[field.name];
    const hintId = `${field.name}-hint`;
    const errorId = `${field.name}-error`;
    const describedBy = error ? `${hintId} ${errorId}` : hintId;

    return (
      <div className="form-field" key={field.name}>
        <label htmlFor={field.name}>
          <span>{field.label}</span>
          <span className="field-source">{field.name}</span>
          {field.required && <span className="required-label">Required</span>}
        </label>
        {field.type === "select" ? (
          <select
            aria-describedby={describedBy}
            aria-invalid={Boolean(error)}
            id={field.name}
            name={field.name}
            onBlur={() => handleBlur(field.name)}
            onChange={(event) => updateField(field.name, event)}
            ref={(element) => {
              inputRefs.current[field.name] = element ?? undefined;
            }}
            value={values[field.name]}
          >
            <option value="">Select an option</option>
            {field.options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        ) : (
          <input
            aria-describedby={describedBy}
            aria-invalid={Boolean(error)}
            id={field.name}
            max={field.max}
            min={field.min}
            name={field.name}
            onBlur={() => handleBlur(field.name)}
            onChange={(event) => updateField(field.name, event)}
            ref={(element) => {
              inputRefs.current[field.name] = element ?? undefined;
            }}
            step={field.step}
            disabled={mode === "thin_file" && field.name === "EXT_SOURCE_1"}
            type="number"
            value={values[field.name]}
          />
        )}
        <span className="field-hint" id={hintId}>
          {field.hint}
        </span>
        {error && (
          <span className="field-error" id={errorId}>
            {error}
          </span>
        )}
      </div>
    );
  }

  const errorCount = Object.values(errors).filter(Boolean).length;

  return (
    <div className="score-page">
      <header className="page-heading">
        <p className="eyebrow">APPLICANT SCORING</p>
        <h1>{compare ? "Compare scoring modes" : "Score an applicant"}</h1>
        <p>
          Enter sample or synthetic data only. Do not enter real personal
          information.
        </p>
        <p className="integration-note">
          Research-only 14-field candidate. Its holdout ROC-AUC and average
          precision (0.691 and 0.175) were below the full-input model (0.759
          and 0.251), and the compact audit found low default recall at the 50% threshold.
          Do not use its output for real lending decisions.
        </p>
      </header>

      {!hasMounted || isAuthLoading ? (
        <section className="model-message" role="status">
          Checking your session…
        </section>
      ) : !user ? (
        <section className="model-message" aria-labelledby="score-signin-title">
          <h2 id="score-signin-title">Sign in to score an applicant</h2>
          <p>
            Sign in using the workspace account control. Scoring is available
            to Analysts and Risk Managers.
          </p>
        </section>
      ) : user.must_change_password ? (
        <section className="model-message" role="alert">
          <h2>Password change required</h2>
          <p>Change your initial password before requesting a score.</p>
        </section>
      ) : !canScore ? (
        <section className="model-message model-message-error" role="alert">
          <h2>Access restricted</h2>
          <p>Scoring is available to Analysts and Risk Managers.</p>
        </section>
      ) : (
      <div className="score-layout">
        <div className="score-form-column">
          <form className="applicant-form" noValidate onSubmit={handleSubmit}>
            {errorCount > 0 && (
              <div className="form-error-summary" role="alert">
                {errorCount === 1
                  ? "Please correct the highlighted field. Focus moved to the first error."
                  : `Please correct the ${errorCount} highlighted fields. Focus moved to the first error.`}
              </div>
            )}

            {scoreError && (
              <div className="form-error-summary" role="alert">
                {scoreError}
              </div>
            )}

            <fieldset disabled={isScoring}>
              <legend>Scoring mode</legend>
              <select aria-label="Scoring mode" value={mode} onChange={(event) => {
                setMode(event.target.value as typeof mode);
                setErrors({});
                setResult(null);
                setComparison(null);
                setScoreError("");
              }}>
                <option value="standard">Standard</option>
                <option value="thin_file">Thin-file (ignores external score)</option>
                <option value="compare">Compare both modes</option>
              </select>
            {applicantFieldGroups.map((group) => (
              <fieldset className="field-group" key={group.title}>
                <legend>{group.title}</legend>
                <p className="field-group-description">{group.description}</p>
                <div className="form-field-grid">{group.fields.map(renderField)}</div>
              </fieldset>
            ))}

            <div className="form-actions">
              <button
                className="button button-primary"
                disabled={isScoring}
                type="submit"
              >
                {isScoring ? "Requesting score…" : "Score applicant"}
              </button>
              <button
                className="button button-secondary"
                onClick={resetForm}
                type="button"
              >
                Reset
              </button>
              <button
                className="button button-tertiary"
                onClick={loadSample}
                type="button"
              >
                Load sample applicant
              </button>
            </div>

            </fieldset>
            {notice && (
              <div className="form-notice" role="status">
                {notice}
              </div>
            )}
          </form>
          <p className="form-footnote">
            Age and gender are optional sensitive attributes. They are included
            to support the project&apos;s documented fairness-aware research.
          </p>
        </div>
        <div className={comparison ? "comparison-results" : undefined}>
          <ScoreResultPanel result={result} />
          {comparison && result && <>
            <p className="comparison-difference">Thin-file minus standard: {((comparison.default_probability - result.default_probability) * 100).toFixed(2)} percentage points.</p>
            <ScoreResultPanel result={comparison} />
          </>}
        </div>
      </div>
      )}
    </div>
  );
}
