import type { CostThresholdAnalysis } from "@/lib/cost-analysis-types";

type ThresholdCostChartProps = {
  analysis: CostThresholdAnalysis;
  costRatio: number;
  threshold: number;
};

const chartWidth = 720;
const chartHeight = 300;
const margins = { top: 20, right: 20, bottom: 42, left: 66 };
const numberFormatter = new Intl.NumberFormat("en", {
  maximumFractionDigits: 3,
});

export function ThresholdCostChart({
  analysis,
  costRatio,
  threshold,
}: ThresholdCostChartProps) {
  const plotWidth = chartWidth - margins.left - margins.right;
  const plotHeight = chartHeight - margins.top - margins.bottom;
  const chartPoints = analysis.points
    .map((point) => ({
      threshold: point.threshold,
      cost:
        (point.fp + point.fn * costRatio) /
        analysis.holdout_rows,
    }))
    .filter((point) => Number.isFinite(point.cost));

  if (!chartPoints.length) {
    return (
      <p className="threshold-chart-note" role="status">
        The selected cost ratio is too large to chart safely.
      </p>
    );
  }

  const minimumThreshold = chartPoints[0].threshold;
  const maximumThreshold = chartPoints[chartPoints.length - 1].threshold;
  const maximumCost = Math.max(...chartPoints.map((point) => point.cost), 0);
  const yMaximum = maximumCost || 1;
  const x = (value: number) =>
    margins.left +
    ((value - minimumThreshold) / (maximumThreshold - minimumThreshold)) *
      plotWidth;
  const y = (value: number) =>
    margins.top + plotHeight * (1 - value / yMaximum);
  const path = chartPoints
    .map(
      (point, index) =>
        `${index === 0 ? "M" : "L"} ${x(point.threshold).toFixed(2)} ${y(point.cost).toFixed(2)}`,
    )
    .join(" ");
  const selectedPoint = chartPoints.find(
    (point) => Math.abs(point.threshold - threshold) < 1e-8,
  );
  const selectedIsOnChart =
    threshold >= minimumThreshold && threshold <= maximumThreshold;

  return (
    <figure className="threshold-cost-chart">
      <svg
        aria-labelledby="threshold-cost-chart-title threshold-cost-chart-description"
        className="threshold-cost-svg"
        role="img"
        viewBox={`0 0 ${chartWidth} ${chartHeight}`}
      >
        <title id="threshold-cost-chart-title">
          Illustrative holdout cost by threshold
        </title>
        <desc id="threshold-cost-chart-description">
          Cost per applicant for each threshold in the saved aggregate holdout
          sweep. The selected threshold is marked when it matches a sweep value.
        </desc>
        {[0, 0.5, 1].map((fraction) => {
          const value = yMaximum * fraction;
          const position = y(value);
          return (
            <g key={fraction}>
              <line
                className="threshold-chart-gridline"
                x1={margins.left}
                x2={chartWidth - margins.right}
                y1={position}
                y2={position}
              />
              <text
                className="threshold-chart-axis-label"
                textAnchor="end"
                x={margins.left - 9}
                y={position + 4}
              >
                {numberFormatter.format(value)}
              </text>
            </g>
          );
        })}
        <line
          className="threshold-chart-axis"
          x1={margins.left}
          x2={chartWidth - margins.right}
          y1={chartHeight - margins.bottom}
          y2={chartHeight - margins.bottom}
        />
        <line
          className="threshold-chart-axis"
          x1={margins.left}
          x2={margins.left}
          y1={margins.top}
          y2={chartHeight - margins.bottom}
        />
        <path className="threshold-chart-line" d={path} />
        {selectedIsOnChart && (
          <line
            className="threshold-chart-selection"
            x1={x(threshold)}
            x2={x(threshold)}
            y1={margins.top}
            y2={chartHeight - margins.bottom}
          />
        )}
        {selectedPoint && (
          <circle
            className="threshold-chart-selected-point"
            cx={x(selectedPoint.threshold)}
            cy={y(selectedPoint.cost)}
            r="5"
          />
        )}
        <text
          className="threshold-chart-axis-label"
          textAnchor="middle"
          x={margins.left}
          y={chartHeight - margins.bottom + 22}
        >
          {minimumThreshold.toFixed(2)}
        </text>
        <text
          className="threshold-chart-axis-label"
          textAnchor="middle"
          x={chartWidth - margins.right}
          y={chartHeight - margins.bottom + 22}
        >
          {maximumThreshold.toFixed(2)}
        </text>
        <text
          className="threshold-chart-axis-title"
          textAnchor="middle"
          x={margins.left + plotWidth / 2}
          y={chartHeight - 4}
        >
          Decision threshold
        </text>
        <text
          className="threshold-chart-axis-title"
          textAnchor="middle"
          transform={`translate(16 ${margins.top + plotHeight / 2}) rotate(-90)`}
        >
          Illustrative cost / applicant
        </text>
      </svg>
      <figcaption className="threshold-chart-note">
        Aggregate holdout estimates only. Cost is expressed in illustrative
        units, not currency.
      </figcaption>
    </figure>
  );
}
