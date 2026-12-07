"""Convert validated API requests into default-risk predictions."""

from __future__ import annotations

from typing import Any

import pandas as pd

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
        return ScoreResponse(
            variant=variant,
            default_probability=probability,
            decision_threshold=threshold,
            prediction=int(probability >= threshold),
        )
