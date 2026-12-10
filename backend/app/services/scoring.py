"""Convert validated API requests into default-risk predictions."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap

from ..schemas.score import (
    BatchScoreRequest,
    BatchScoreResponse,
    ReasonCode,
    ScoreCompareResponse,
    ScoreRequest,
    ScoreResponse,
)
from src.ml.preprocessing import EXTERNAL_SCORE_COLUMNS


class ScoringService:
    def __init__(self, model_loader: Any):
        self.model_loader = model_loader

    def score(
        self,
        request: ScoreRequest,
        threshold: float = 0.5,
    ) -> ScoreResponse:
        metadata = self.model_loader.metadata
        if metadata is None:
            raise RuntimeError("Models are not loaded.")
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("Threshold must be between 0 and 1.")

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

        reasons = self._reason_codes(model, frame)
        return ScoreResponse(
            variant=variant,
            model_version=metadata["version"],
            default_probability=probability,
            decision_threshold=threshold,
            prediction=int(probability >= threshold),
            reasons=reasons,
        )

    def compare(
        self,
        applicant: dict[str, Any],
        threshold: float = 0.5,
    ) -> ScoreCompareResponse:
        """Score the same applicant with standard and thin-file feature sets."""
        standard = self.score(
            ScoreRequest(variant="standard", applicant=dict(applicant)),
            threshold,
        )
        thin_file = self.score(
            ScoreRequest(variant="thin_file", applicant=dict(applicant)),
            threshold,
        )
        return ScoreCompareResponse(standard=standard, thin_file=thin_file)

    def score_batch(
        self,
        request: BatchScoreRequest,
        threshold: float = 0.5,
    ) -> BatchScoreResponse:
        """Score every applicant with one selected variant or fail the batch."""
        results = [
            self.score(
                ScoreRequest(variant=request.variant, applicant=dict(applicant)),
                threshold,
            )
            for applicant in request.applicants
        ]
        return BatchScoreResponse(results=results)

    @staticmethod
    def _reason_codes(model: Any, frame: pd.DataFrame) -> list[ReasonCode]:
        """Return the five largest local SHAP contributions for one applicant."""
        calibrated_classifiers = getattr(model, "calibrated_classifiers_", None)
        pipeline = calibrated_classifiers[0].estimator if calibrated_classifiers else model

        cleaner = pipeline.named_steps["preprocessing"]
        cleaned = cleaner.named_steps["application_cleaner"].transform(frame)
        matrix = cleaner.named_steps["column_transformer"].transform(cleaned)
        if hasattr(matrix, "toarray"):
            matrix = matrix.toarray()

        feature_names = cleaner.named_steps["column_transformer"].get_feature_names_out()
        classifier = pipeline.named_steps["classifier"]
        shap_values = np.asarray(
            shap.TreeExplainer(classifier).shap_values(matrix),
            dtype=np.float64,
        )
        if shap_values.ndim == 3:
            if shap_values.shape[2] != 2:
                raise ValueError("SHAP returned an unsupported class dimension.")
            shap_values = shap_values[:, :, 1]
        if shap_values.ndim != 2 or shap_values.shape[0] != 1:
            raise ValueError("SHAP must return one contribution vector for the applicant.")
        if shap_values.shape[1] != len(feature_names):
            raise ValueError("SHAP contributions do not match the transformed feature schema.")

        contributions = shap_values[0]
        if not np.isfinite(contributions).all():
            raise ValueError("SHAP returned non-finite contribution values.")

        top_indices = np.argsort(np.abs(contributions))[::-1][:5]
        return [
            ReasonCode(
                feature=str(feature_names[index]).replace("numeric__", "").replace(
                    "categorical__", ""
                ),
                shap_value=float(contributions[index]),
                effect=(
                    "increases_risk"
                    if contributions[index] > 0
                    else "decreases_risk"
                ),
            )
            for index in top_indices
        ]
