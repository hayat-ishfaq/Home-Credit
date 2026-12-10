export type PredictionHistoryItem = {
  id: string;
  source: "single" | "compare" | "batch";
  variant: "standard" | "thin_file";
  default_probability: number;
  decision_threshold: number;
  prediction: 0 | 1;
  version: string;
  created_at: string;
};

export type PredictionHistoryDetail = PredictionHistoryItem & {
  reasons: {
    feature: string;
    shap_value: number;
    effect: "increases_risk" | "decreases_risk";
  }[];
};

export type PredictionHistoryPage = {
  items: PredictionHistoryItem[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
};
