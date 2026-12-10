"""Persist prediction history without retaining applicant feature values."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import Application, ModelVersion, Prediction, User
from backend.app.schemas.score import ScoreResponse

HistorySource = Literal["single", "compare", "batch"]


def _model_version(
    session: Session,
    metadata: Mapping[str, Any],
    variant: str,
    cache: dict[str, ModelVersion],
) -> ModelVersion:
    cached = cache.get(variant)
    if cached is not None:
        return cached

    variant_metadata = metadata.get("variants", {}).get(variant)
    if not isinstance(variant_metadata, dict):
        raise RuntimeError(f"Model metadata is missing the {variant} variant.")
    checksum = variant_metadata.get("sha256")
    filename = variant_metadata.get("artifact_file")
    version = metadata.get("version")
    if not isinstance(checksum, str) or len(checksum) != 64:
        raise RuntimeError(f"Model metadata has an invalid checksum for {variant}.")
    if not isinstance(filename, str):
        raise RuntimeError(f"Model metadata has no artifact filename for {variant}.")
    if not isinstance(version, str) or not version.strip():
        raise RuntimeError("Model metadata has no valid version label.")

    version_label = f"{version}-{checksum[:12]}"
    if len(version_label) > 64:
        raise RuntimeError("Model version label exceeds the database limit.")
    statement = select(ModelVersion).where(
        ModelVersion.variant == variant,
        ModelVersion.version_label == version_label,
    )
    existing = session.scalar(statement)
    if existing is not None:
        if existing.sha256 != checksum:
            raise RuntimeError("Model version label does not match its stored checksum.")
        cache[variant] = existing
        return existing

    model_version = ModelVersion(
        variant=variant,
        version_label=version_label,
        artifact_filename=filename,
        sha256=checksum,
        metadata_json={
            "model": variant_metadata.get("model"),
            "artifact_file": filename,
            "version": version,
            "sha256": checksum,
        },
    )
    try:
        with session.begin_nested():
            session.add(model_version)
            session.flush()
    except IntegrityError:
        existing = session.scalar(statement)
        if existing is None:
            raise
        if existing.sha256 != checksum:
            raise RuntimeError("Model version label does not match its stored checksum.")
        model_version = existing
    cache[variant] = model_version
    return model_version


def record_predictions(
    session: Session,
    user: User,
    model_metadata: Mapping[str, Any] | None,
    applicant: Mapping[str, Any],
    results: list[ScoreResponse],
    source: HistorySource,
    *,
    batch_job_id: UUID | None = None,
    model_versions: dict[str, ModelVersion] | None = None,
) -> None:
    if model_metadata is None:
        raise RuntimeError("Model metadata is unavailable; prediction history cannot be saved.")
    if not results:
        raise ValueError("At least one prediction result is required.")
    if (source == "batch") != (batch_job_id is not None):
        raise ValueError("Batch predictions must reference exactly one batch job.")

    canonical_input = json.dumps(
        applicant,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    application = Application(
        applicant_hash=hashlib.sha256(canonical_input).hexdigest(),
        submitted_by_user_id=user.id,
    )
    session.add(application)
    session.flush()

    version_cache = model_versions if model_versions is not None else {}
    for result in results:
        model_version = _model_version(
            session,
            model_metadata,
            result.variant,
            version_cache,
        )
        session.add(
            Prediction(
                application_id=application.id,
                scored_by_user_id=user.id,
                batch_job_id=batch_job_id,
                model_version_id=model_version.id,
                source=source,
                variant=result.variant,
                default_probability=result.default_probability,
                decision_threshold=result.decision_threshold,
                prediction=result.prediction,
                reason_codes=[
                    reason.model_dump(mode="json") for reason in result.reasons
                ],
            )
        )
