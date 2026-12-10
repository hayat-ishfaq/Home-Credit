export type CostThresholdPoint = {
  threshold: number;
  tn: number;
  fp: number;
  fn: number;
  tp: number;
};

export type CostThresholdAnalysis = {
  variant: "standard" | "thin_file";
  holdout_rows: number;
  created_at_utc: string;
  cost_assumption: string;
  points: CostThresholdPoint[];
};
