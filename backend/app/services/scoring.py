"""Convert validated API requests into default-risk predictions."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap

from ..schemas.score import ScoreRequest, ScoreResponse


class ScoringService:
    def __init__(self, model_loader: Any):
        self.model_loader = model_loader

    def score(self, request: ScoreRequest) -> ScoreResponse:
        metadata = self.model_loader.metadata
        if metadata is None:
            raise RuntimeError("Models are not loaded.")

        variant = request.variant
        input_features = metadata["variants"][variant]["input_features"]
        values = request.applicant

        missing = [feature for feature in input_features if feature not in values]
        unexpected = sorted(set(values) - set(input_features))
        if missing:
            raise ValueError("Missing applicant features: " + ", ".join(missing))
        if unexpected:
            raise ValueError("Unexpected applicant features: " + ", ".join(unexpected))

        if variant == "thin_file":
            values["EXT_SOURCE_1"] = None
            values["EXT_SOURCE_2"] = None
            values["EXT_SOURCE_3"] = None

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
