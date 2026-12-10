import type {
  CalibrationCurvePoint,
  ModelVariant,
} from "@/lib/model-info-types";

type CalibrationChartProps = {
  points: CalibrationCurvePoint[];
  variant: ModelVariant;
};

const chartWidth = 640;
const chartHeight = 360;
const plot = { left: 58, right: 24, top: 20, bottom: 56 };
const plotWidth = chartWidth - plot.left - plot.right;
const plotHeight = chartHeight - plot.top - plot.bottom;
const ticks = [0, 0.25, 0.5, 0.75, 1];

function coordinates(point: CalibrationCurvePoint) {
  return {
    x: plot.left + point.mean_predicted_probability * plotWidth,
    y: plot.top + (1 - point.observed_default_rate) * plotHeight,
  };
}

function linePath(points: CalibrationCurvePoint[]): string {
  return points
    .map((point, index) => {
      const { x, y } = coordinates(point);
      return `${index === 0 ? "M" : "L"} ${x} ${y}`;
    })
    .join(" ");
}

export function CalibrationChart({ points, variant }: CalibrationChartProps) {
  const before = points
    .filter((point) => point.variant === variant && point.phase === "before")
    .sort((left, right) => left.bin_index - right.bin_index);
  const after = points
    .filter((point) => point.variant === variant && point.phase === "after")
    .sort((left, right) => left.bin_index - right.bin_index);
  const variantLabel = variant === "thin_file" ? "Thin-file" : "Standard";

  return (
    <figure className="calibration-figure">
      <svg
        aria-describedby="calibration-chart-description"
        aria-labelledby="calibration-chart-title"
        className="calibration-chart"
        role="img"
        viewBox={`0 0 ${chartWidth} ${chartHeight}`}
      >
        <title id="calibration-chart-title">
          {variantLabel} model calibration curve
        </title>
        <desc id="calibration-chart-description">
          Observed default rate compared with mean predicted probability.
          Closer alignment to the diagonal indicates better calibration.
        </desc>
        {ticks.map((tick) => {
          const x = plot.left + tick * plotWidth;
          const y = plot.top + (1 - tick) * plotHeight;
          return (
            <g key={tick}>
              <line
                className="chart-grid-line"
                x1={plot.left}
                x2={chartWidth - plot.right}
                y1={y}
                y2={y}
              />
              <line
                className="chart-grid-line"
                x1={x}
                x2={x}
                y1={plot.top}
                y2={chartHeight - plot.bottom}
              />
              <text className="chart-tick" textAnchor="end" x={plot.left - 10} y={y + 4}>
                {Math.round(tick * 100)}%
              </text>
              <text
                className="chart-tick"
                textAnchor="middle"
                x={x}
                y={chartHeight - plot.bottom + 22}
              >
                {Math.round(tick * 100)}%
              </text>
            </g>
          );
        })}
        <line
          className="chart-ideal-line"
          x1={plot.left}
          x2={chartWidth - plot.right}
          y1={chartHeight - plot.bottom}
          y2={plot.top}
        />
        {before.length > 1 && (
          <path className="chart-before-line" d={linePath(before)} />
        )}
        {after.length > 1 && (
          <path className="chart-after-line" d={linePath(after)} />
        )}
        {before.map((point) => {
          const { x, y } = coordinates(point);
          return (
            <circle
              className="chart-before-point"
              key={`before-${point.bin_index}`}
              r="4"
              cx={x}
              cy={y}
            >
              <title>
                Before calibration, bin {point.bin_index + 1}: predicted{" "}
                {(point.mean_predicted_probability * 100).toFixed(1)}%, observed{" "}
                {(point.observed_default_rate * 100).toFixed(1)}%, n=
                {point.count}
              </title>
            </circle>
          );
        })}
        {after.map((point) => {
          const { x, y } = coordinates(point);
          return (
            <circle
              className="chart-after-point"
              key={`after-${point.bin_index}`}
              r="4"
              cx={x}
              cy={y}
            >
              <title>
                After calibration, bin {point.bin_index + 1}: predicted{" "}
                {(point.mean_predicted_probability * 100).toFixed(1)}%, observed{" "}
                {(point.observed_default_rate * 100).toFixed(1)}%, n=
                {point.count}
              </title>
            </circle>
          );
        })}
        <text
          className="chart-axis-label"
          textAnchor="middle"
          x={plot.left + plotWidth / 2}
          y={chartHeight - 8}
        >
          Mean predicted default probability
        </text>
        <text
          className="chart-axis-label"
          textAnchor="middle"
          transform={`rotate(-90 16 ${plot.top + plotHeight / 2})`}
          x="16"
          y={plot.top + plotHeight / 2}
        >
          Observed default rate
        </text>
      </svg>
      <figcaption className="calibration-legend">
        <span><i className="legend-before" /> Before calibration</span>
        <span><i className="legend-after" /> After calibration</span>
        <span><i className="legend-ideal" /> Perfect calibration</span>
      </figcaption>
    </figure>
  );
}
