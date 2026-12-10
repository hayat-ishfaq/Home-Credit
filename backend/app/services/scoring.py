"""Convert validated API requests into default-risk predictions."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap

from ..schemas.score import ScoreCompareResponse, ScoreRequest, ScoreResponse
from src.ml.preprocessing import EXTERNAL_SCORE_COLUMNS


class ScoringService:
    def __init__(self, model_loader: Any):
        self.model_loader = model_loader

    def score(self, request: ScoreRequest) -> ScoreResponse:
        metadata = self.model_loader.metadata
        if metadata is None:
            raise RuntimeError("Models are not loaded.")

        variant = request.variant
        input_features = metadata["variants"][variant]["input_features"]
        values = dict(request.applicant)

        missing = [feature for feature in input_features if feature not in values]
        ignored_thin_file_features = (
            set(EXTERNAL_SCORE_COLUMNS) if variant == "thin_file" else set()
        )
        unexpected = sorted(set(values) - set(input_features) - ignored_thin_file_features)
        if missing:
            raise ValueError("Missing applicant features: " + ", ".join(missing))
        if unexpected:
            raise ValueError("Unexpected applicant features: " + ", ".join(unexpected))

        row = {feature: values.get(feature, None) for feature in input_features}
        frame = pd.DataFrame([row], columns=input_features)
        model = self.model_loader.get(variant)
        probability = float(model.predict_proba(frame)[:, 1][0])

        threshold = 0.5
        reasons = self._reason_codes(model, frame)
        return ScoreResponse(
            variant=variant,
            default_probability=probability,
            decision_threshold=threshold,
            prediction=int(probability >= threshold),
            reasons=reasons,
        )

    def compare(self, applicant: dict[str, Any]) -> ScoreCompareResponse:
        """Score the same applicant with standard and thin-file feature sets."""
        standard = self.score(
            ScoreRequest(variant="standard", applicant=dict(applicant))
        )
        thin_file = self.score(
            ScoreRequest(variant="thin_file", applicant=dict(applicant))
        )
        return ScoreCompareResponse(standard=standard, thin_file=thin_file)

    @staticmethod
    def _reason_codes(model: Any, frame: pd.DataFrame) -> list[dict[str, float | str]]:
        """Return up to five local SHAP reasons without storing applicant values."""
        try:
            calibrated_classifiers = getattr(model, "calibrated_classifiers_", None)
            pipeline = calibrated_classifiers[0].estimator if calibrated_classifiers else model

            cleaner = pipeline.named_steps["preprocessing"]
            cleaned = cleaner.named_steps["application_cleaner"].transform(frame)
            matrix = cleaner.named_steps["column_transformer"].transform(cleaned)
            if hasattr(matrix, "toarray"):
                matrix = matrix.toarray()

            feature_names = cleaner.named_steps["column_transformer"].get_feature_names_out()
            classifier = pipeline.named_steps["classifier"]
            shap_values = np.asarray(shap.TreeExplainer(classifier).shap_values(matrix))
            if shap_values.ndim == 3:
                shap_values = shap_values[:, :, 1]
            values = shap_values[0] if shap_values.ndim == 2 else shap_values.reshape(-1)

            ranked = sorted(
                zip(feature_names.tolist(), values.tolist()),
                key=lambda item: abs(float(item[1])),
                reverse=True,
            )[:5]
            return [
                {
                    "feature": str(feature).replace("numeric__", "").replace("categorical__", ""),
                    "shap_value": float(value),
                    "effect": "increases_risk" if float(value) > 0 else "decreases_risk",
                }
                for feature, value in ranked
                if np.isfinite(value)
            ]
        except Exception:
            return []
