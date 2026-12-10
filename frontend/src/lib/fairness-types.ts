export type FairnessModelVariant =
  | "with_sensitive_features"
  | "without_sensitive_features";
export type SensitiveAttribute = "gender" | "age_band";
export type FairnessMetric = "approval_rate" | "tpr" | "fpr";

export type FairnessGroupMetric = {
  model_variant: FairnessModelVariant;
  sensitive_attribute: SensitiveAttribute;
  group: string;
  threshold: number;
  applicant_count: number;
  actual_default_count: number;
  actual_nondefault_count: number;
  approved_count: number;
  predicted_default_count: number;
  true_positive: number;
  false_positive: number;
  false_negative: number;
  true_negative: number;
  approval_rate: number;
  tpr: number | null;
  fpr: number | null;
};

export type FairnessGapSummary = {
  model_variant: FairnessModelVariant;
  sensitive_attribute: SensitiveAttribute;
  metric: FairnessMetric;
  gap_max_minus_min: number;
  minimum_group: string;
  minimum_rate: number;
  maximum_group: string;
  maximum_rate: number;
  eligible_group_count: number;
  excluded_groups: string[];
  minimum_group_size: number;
  gap_without_minus_with: number | null;
};

export type FairnessInformation = {
  audited_at_utc: string;
  holdout_row_count: number;
  threshold: number;
  threshold_source: string;
  minimum_group_size_for_gap: number;
  group_metrics: FairnessGroupMetric[];
  gap_summaries: FairnessGapSummary[];
  interpretation_note: string;
};

export function fairnessGroupLabel(
  attribute: SensitiveAttribute,
  value: string,
): string {
  if (attribute === "gender") {
    if (value === "F") return "Female (F)";
    if (value === "M") return "Male (M)";
    if (value === "XNA") return "Not recorded (XNA)";
  }
  return value;
}
