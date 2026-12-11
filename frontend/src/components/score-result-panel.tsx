import { useId } from "react";
import type { ScoreResult } from "@/lib/score-types";

type ScoreResultPanelProps = {
  result?: ScoreResult | null;
  modelVersion?: string | null;
};

const probabilityFormatter = new Intl.NumberFormat("en", {
  style: "percent",
  maximumFractionDigits: 1,
});

const contributionFormatter = new Intl.NumberFormat("en", {
  maximumFractionDigits: 4,
  signDisplay: "always",
});

export function ScoreResultPanel({
  result,
  modelVersion,
}: ScoreResultPanelProps) {
  const titleId = useId();
  const reasonsId = useId();
  if (!result) {
    return (
      <section
        aria-labelledby={titleId}
        className="score-result-panel"
      >
        <div className="result-panel-heading">
          <div>
            <p className="eyebrow">RESULT</p>
            <h2 id={titleId}>Score result</h2>
          </div>
          <span className="result-state">Waiting</span>
        </div>
        <div className="result-empty-state">
          <span aria-hidden="true" className="result-empty-mark">
            —
          </span>
          <h3>No score yet</h3>
          <p>
            Submit a valid synthetic form to request a probability and
            explanation from the compact research model.
          </p>
        </div>
        <p className="result-panel-note">
          No sample prediction is fabricated. A score appears only after the
          backend returns a response.
        </p>
        <p className="result-disclaimer">
          Decision support only. Trained on a public dataset. Not for real
          lending decisions. A person should make the final decision.
        </p>
      </section>
    );
  }

  const probability = Math.min(1, Math.max(0, result.default_probability));
  const threshold = Math.min(1, Math.max(0, result.decision_threshold));
  const probabilityPercent = probability * 100;
  const thresholdPercent = threshold * 100;
  const isHighRisk = result.prediction === 1;
  const displayedModelVersion = modelVersion ?? result.model_version;
  const modelMode =
    result.variant === "thin_file" ? "Thin-file form" : "Standard form";
  const maxContribution = Math.max(
    0,
    ...result.reasons.map((reason) => Math.abs(reason.shap_value)),
  );

  return (
    <section
      aria-labelledby={titleId}
      aria-live="polite"
      className="score-result-panel"
    >
      <div className="result-panel-heading">
        <div>
          <p className="eyebrow">RESULT</p>
          <h2 id={titleId}>Score result</h2>
        </div>
        <span className="result-mode">
          {modelMode}
        </span>
      </div>

      <div className="result-probability">
        <span className="result-label">Default probability</span>
        <span className="probability-value">
          {probabilityFormatter.format(probability)}
        </span>
      </div>

      <div
        aria-label={`Default probability ${probabilityFormatter.format(probability)}; decision threshold ${probabilityFormatter.format(threshold)}`}
        aria-valuemax={100}
        aria-valuemin={0}
        aria-valuenow={probabilityPercent}
        aria-valuetext={`${probabilityFormatter.format(probability)} default probability`}
        className="probability-meter"
        role="meter"
      >
        <span
          aria-hidden="true"
          className="probability-meter-fill"
          style={{ width: `${probabilityPercent}%` }}
        />
        <span
          aria-hidden="true"
          className="probability-threshold-marker"
          style={{ left: `${thresholdPercent}%` }}
        />
      </div>
      <div className="probability-scale">
        <span>0%</span>
        <span className="threshold-caption">
          Threshold {probabilityFormatter.format(threshold)}
        </span>
        <span>100%</span>
      </div>

      <div
        className={`result-risk-badge ${isHighRisk ? "risk-high" : "risk-unclassified"}`}
      >
        <span aria-hidden="true">{isHighRisk ? "!" : "i"}</span>
        <strong>
          {isHighRisk ? "High risk" : probability < 0.10 ? "Low risk" : "Medium risk"}
        </strong>
      </div>
      <p className="risk-band-note">
        Research display bands: Low below 10%, Medium from 10% to below the decision threshold, High at or above the threshold.
      </p>

      <dl className="result-metadata">
        <div>
          <dt>Model mode</dt>
          <dd>{modelMode} candidate</dd>
        </div>
        <div>
          <dt>Model version</dt>
          <dd>{displayedModelVersion || "Not provided by the score response"}</dd>
        </div>
      </dl>

      <section aria-labelledby={reasonsId} className="reasons-section">
        <h3 id={reasonsId}>What influenced this score</h3>
        <p className="reasons-caption">
          Explains the model, not the real-world cause.
        </p>
        {result.reasons.length > 0 ? (
          <ol className="reason-list">
            {result.reasons.slice(0, 5).map((reason) => {
              const magnitude = Math.abs(reason.shap_value);
              const barWidth =
                maxContribution === 0 ? 0 : (magnitude / maxContribution) * 100;
              const increasesRisk = reason.effect === "increases_risk";

              return (
                <li className="reason-item" key={reason.feature}>
                  <div className="reason-heading">
                    <span className="reason-feature">{reason.feature}</span>
                    <span
                      className={`reason-effect ${increasesRisk ? "effect-increase" : "effect-decrease"}`}
                    >
                      <span aria-hidden="true">{increasesRisk ? "↑" : "↓"}</span>
                      {increasesRisk ? "Raises risk" : "Lowers risk"}
                    </span>
                  </div>
                  <div aria-hidden="true" className="reason-bar-track">
                    <span
                      className={`reason-bar ${increasesRisk ? "bar-increase" : "bar-decrease"}`}
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                  <span className="reason-value">
                    Contribution {contributionFormatter.format(reason.shap_value)}
                  </span>
                </li>
              );
            })}
          </ol>
        ) : (
          <p className="reason-data-unavailable">
            No explanation data was returned. Do not treat this as a complete
            score result.
          </p>
        )}
      </section>

      <p className="result-disclaimer">
        Decision support only. Trained on a public dataset. Not for real lending
        decisions. A person should make the final decision.
      </p>
    </section>
  );
}
