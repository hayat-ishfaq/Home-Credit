export type ScoreReason = {
  feature: string;
  shap_value: number;
  effect: "increases_risk" | "decreases_risk";
};

export type ScoreResult = {
  variant: "standard" | "thin_file";
  model_version: string;
  default_probability: number;
  decision_threshold: number;
  prediction: 0 | 1;
  reasons: ScoreReason[];
};
