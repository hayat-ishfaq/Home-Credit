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
import { ScoreResultPanel } from "@/components/score-result-panel";

export default function ScorePage() {
  const [values, setValues] =
    useState<ApplicantFormValues>(emptyApplicantForm);
  const [errors, setErrors] = useState<ApplicantFormErrors>({});
  const [notice, setNotice] = useState("");
  const inputRefs = useRef<
    Partial<Record<ApplicantFieldName, HTMLInputElement | HTMLSelectElement>>
  >({});

  function updateField(
    name: ApplicantFieldName,
    event: ChangeEvent<HTMLInputElement | HTMLSelectElement>,
  ) {
    const value = event.currentTarget.value;
    setValues((current) => ({ ...current, [name]: value }));
    setErrors((current) => ({ ...current, [name]: undefined }));
    setNotice("");
  }

  function handleBlur(name: ApplicantFieldName) {
    const error = validateApplicantField(name, values[name]);
    setErrors((current) => ({ ...current, [name]: error }));
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    const nextErrors = validateApplicantForm(values);
    setErrors(nextErrors);
    const firstInvalidField = applicantFieldGroups
      .flatMap((group) => group.fields)
      .find((field) => nextErrors[field.name]);

    if (firstInvalidField) {
      requestAnimationFrame(() => inputRefs.current[firstInvalidField.name]?.focus());
      return;
    }

    toApplicantPayload(values);
    setNotice(
      "Your details are valid, but no score was requested. The current API requires full model inputs; this 14-field form model is not integrated yet. Your entries were not sent.",
    );
  }

  function resetForm() {
    setValues(emptyApplicantForm);
    setErrors({});
    setNotice("");
  }

  function loadSample() {
    setValues(sampleApplicantForm);
    setErrors({});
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
        <h1>Score an applicant</h1>
        <p>
          Enter sample or synthetic data only. Do not enter real personal
          information.
        </p>
        <p className="integration-note">
          This 14-field form is not yet compatible with the active full-input
          API. Submitting validates the form only; no values are sent.
        </p>
      </header>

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

            {applicantFieldGroups.map((group) => (
              <fieldset className="field-group" key={group.title}>
                <legend>{group.title}</legend>
                <p className="field-group-description">{group.description}</p>
                <div className="form-field-grid">{group.fields.map(renderField)}</div>
              </fieldset>
            ))}

            <div className="form-actions">
              <button className="button button-primary" type="submit">
                Score applicant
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
        <ScoreResultPanel />
      </div>

    </div>
  );
}
