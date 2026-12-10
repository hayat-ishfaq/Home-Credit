export type ModelVariant = "standard" | "thin_file";

export type ModelVariantMetrics = {
  algorithm: string;
  training_rows: number;
  roc_auc: number;
  pr_auc_average_precision: number;
  ks_statistic: number;
  brier_score: number;
};

export type CalibrationCurvePoint = {
  variant: ModelVariant;
  phase: "before" | "after";
  bin_index: number;
  count: number;
  mean_predicted_probability: number;
  observed_default_rate: number;
};

export type ModelInformation = {
  version: string;
  created_at_utc: string;
  dataset: string;
  calibration_method: string;
  calibration_cv_splits: number;
  calibration_fit_rows: number;
  holdout_rows: number;
  variants: Record<ModelVariant, ModelVariantMetrics>;
  calibration_curve: CalibrationCurvePoint[];
};
