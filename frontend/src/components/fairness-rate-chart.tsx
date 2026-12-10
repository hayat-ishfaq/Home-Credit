import {
  fairnessGroupLabel,
  type FairnessGroupMetric,
  type FairnessMetric,
  type SensitiveAttribute,
} from "@/lib/fairness-types";

type FairnessRateChartProps = {
  groups: FairnessGroupMetric[];
  metric: FairnessMetric;
  attribute: SensitiveAttribute;
};

const chartWidth = 720;
const rowHeight = 46;
const chartTop = 22;
const chartBottom = 48;
const plotLeft = 128;
const plotRight = 102;
const plotWidth = chartWidth - plotLeft - plotRight;
const ticks = [0, 0.25, 0.5, 0.75, 1];

const metricLabels: Record<FairnessMetric, string> = {
  approval_rate: "Approval rate",
  tpr: "True positive rate",
  fpr: "False positive rate",
};

export function FairnessRateChart({
  groups,
  metric,
  attribute,
}: FairnessRateChartProps) {
  const chartHeight = chartTop + groups.length * rowHeight + chartBottom;
  const attributeLabel = attribute === "gender" ? "gender" : "age band";

  return (
    <figure className="fairness-chart-figure">
      <div className="fairness-chart-scroll">
        <svg
          aria-describedby="fairness-chart-description"
          aria-labelledby="fairness-chart-title"
          className="fairness-rate-chart"
          role="img"
          viewBox={`0 0 ${chartWidth} ${chartHeight}`}
        >
          <title id="fairness-chart-title">
            {metricLabels[metric]} by {attributeLabel}
          </title>
          <desc id="fairness-chart-description">
            Group rates at the fixed audit threshold. The horizontal axis runs
            from zero to one hundred percent. This descriptive comparison does
            not define a fairness pass or fail.
          </desc>
          {ticks.map((tick) => {
            const x = plotLeft + tick * plotWidth;
            return (
              <g key={tick}>
                <line
                  className="chart-grid-line"
                  x1={x}
                  x2={x}
                  y1={chartTop - 8}
                  y2={chartHeight - chartBottom}
                />
                <text
                  className="chart-tick"
                  textAnchor="middle"
                  x={x}
                  y={chartHeight - chartBottom + 20}
                >
                  {Math.round(tick * 100)}%
                </text>
              </g>
            );
          })}
          {groups.map((group, index) => {
            const y = chartTop + index * rowHeight + rowHeight / 2;
            const rate = group[metric];
            const label = fairnessGroupLabel(attribute, group.group);
            return (
              <g key={group.group}>
                <text
                  className="fairness-chart-group"
                  textAnchor="end"
                  x={plotLeft - 12}
                  y={y + 4}
                >
                  {label}
                </text>
                {rate === null ? (
                  <text className="fairness-chart-missing" x={plotLeft} y={y + 4}>
                    Not calculated
                  </text>
                ) : (
                  <>
                    <rect
                      className="fairness-chart-bar"
                      height="20"
                      width={rate * plotWidth}
                      x={plotLeft}
                      y={y - 10}
                      rx="4"
                    />
                    <text
                      className="fairness-chart-value"
                      x={plotLeft + rate * plotWidth + 8}
                      y={y + 4}
                    >
                      {(rate * 100).toFixed(2)}% · n=
                      {group.applicant_count.toLocaleString("en")}
                    </text>
                  </>
                )}
              </g>
            );
          })}
          <text
            className="chart-axis-label"
            textAnchor="middle"
            x={plotLeft + plotWidth / 2}
            y={chartHeight - 8}
          >
            {metricLabels[metric]}
          </text>
        </svg>
      </div>
    </figure>
  );
}
