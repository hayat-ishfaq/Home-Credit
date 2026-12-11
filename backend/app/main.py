"""CreditLens FastAPI application."""

import os
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session

from .db.models import BatchJob, ModelVersion, User
from .db.session import get_session
from .routers.api_keys import router as api_keys_router
from .routers.admin_users import router as admin_users_router
from .routers.audit import router as audit_router
from .routers.auth import router as auth_router
from .routers.history import router as history_router
from .routers.model_info import router as model_info_router
from .routers.settings import router as settings_router
from .schemas.score import (
    BatchScoreRequest,
    BatchScoreResponse,
    MAX_BATCH_SIZE,
    ScoreInputSchemaResponse,
    ScoreCompareRequest,
    ScoreCompareResponse,
    FormCompareRequest,
    FormScoreRequest,
    ScoreRequest,
    ScoreResponse,
    ScoreVariant,
)
from .security.auth import get_current_user
from .security.authorization import (
    public_endpoint,
    require_roles,
    validate_route_permissions,
)
from .services.history import record_predictions
from .services.audit import record_audit_event
from .services.model_loader import ModelLoader
from .services.settings import current_cost_settings
from .services.scoring import ScoringService

app = FastAPI(
    title="CreditLens API",
    version="1.0.0",
    description="Decision-support API for Home Credit default-risk scoring.",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
cors_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]
if "*" in cors_origins:
    raise RuntimeError("CORS_ALLOWED_ORIGINS must list explicit origins.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Accept", "Authorization", "Content-Type", "X-API-Key"],
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
model_loader = ModelLoader(PROJECT_ROOT / "models" / "v1")
scoring_service = ScoringService(model_loader)
form_model_loader = ModelLoader(PROJECT_ROOT / "models" / "app_input" / "v1")
form_scoring_service = ScoringService(form_model_loader)
app.state.model_loader = model_loader
app.state.form_model_loader = form_model_loader
app.include_router(audit_router)
app.include_router(api_keys_router)
app.include_router(admin_users_router)
app.include_router(auth_router)
app.include_router(history_router)
app.include_router(model_info_router)
app.include_router(settings_router)


@app.get(
    "/openapi.json",
    include_in_schema=False,
    dependencies=[require_roles("admin", "risk_manager", "analyst")],
)
def openapi_schema() -> JSONResponse:
    return JSONResponse(app.openapi())


@app.get(
    "/docs",
    include_in_schema=False,
    dependencies=[require_roles("admin", "risk_manager", "analyst")],
)
def swagger_docs() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - Swagger UI",
    )


@app.get(
    "/redoc",
    include_in_schema=False,
    dependencies=[require_roles("admin", "risk_manager", "analyst")],
)
def redoc_docs() -> HTMLResponse:
    return get_redoc_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - ReDoc",
    )


@app.on_event("startup")
def load_verified_models() -> None:
    """Load integrity-verified model artifacts before serving requests."""
    model_loader.load()
    form_model_loader.load()


@app.get("/health", dependencies=[public_endpoint()])
def health() -> dict[str, str]:
    """Report API availability without loading applicant data or models."""
    return {"status": "ok", "service": "creditlens-api"}


@app.get(
    "/score/schema",
    response_model=ScoreInputSchemaResponse,
    dependencies=[
        require_roles(
            "risk_manager",
            "analyst",
            api_key_scope="batch",
        )
    ],
)
def score_input_schema(
    request: Request,
    variant: ScoreVariant = Query(default="standard"),
) -> ScoreInputSchemaResponse:
    """Return the active model's input field names and CSV parsing types."""
    loader = getattr(request.app.state, "model_loader", None)
    metadata = getattr(loader, "metadata", None)
    variants = metadata.get("variants") if isinstance(metadata, Mapping) else None
    model_variant = variants.get(variant) if isinstance(variants, Mapping) else None
    features = model_variant.get("input_features") if isinstance(model_variant, Mapping) else None
    if (
        not isinstance(features, list)
        or not features
        or not all(isinstance(feature, str) and feature for feature in features)
        or len(set(features)) != len(features)
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scoring input schema is temporarily unavailable.",
        )

    try:
        model = loader.get(variant)
        calibrated_classifiers = getattr(model, "calibrated_classifiers_", None)
        pipeline = (
            calibrated_classifiers[0].estimator
            if calibrated_classifiers
            else model
        )
        preprocessor = pipeline.named_steps["preprocessing"]
        column_transformer = preprocessor.named_steps["column_transformer"]
        transformed_columns = {
            name: columns
            for name, _transformer, columns in column_transformer.transformers_
            if name in {"numeric", "categorical"}
        }
        numeric_after_cleaning = set(transformed_columns["numeric"])
        categorical_features = set(transformed_columns["categorical"])
    except (AttributeError, IndexError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scoring input schema is temporarily unavailable.",
        ) from exc

    derived_numeric = {
        "AGE_YEARS",
        "EMPLOYED_YEARS",
        "DAYS_EMPLOYED_ANOMALY",
    }
    numeric_features = numeric_after_cleaning - derived_numeric
    numeric_features.update(
        feature
        for feature in ("DAYS_BIRTH", "DAYS_EMPLOYED")
        if feature in features
    )
    feature_set = set(features)
    if (
        numeric_features & categorical_features
        or numeric_features | categorical_features != feature_set
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scoring input schema is temporarily unavailable.",
        )

    return ScoreInputSchemaResponse(
        variant=variant,
        features=features,
        numeric_features=[
            feature for feature in features if feature in numeric_features
        ],
        categorical_features=[
            feature for feature in features if feature in categorical_features
        ],
        max_batch_size=MAX_BATCH_SIZE,
    )


@app.post(
    "/score",
    response_model=ScoreResponse,
    name="score",
    summary="Score an applicant's credit risk",
    description="Accepts an applicant's data and returns a credit risk score.",
    dependencies=[require_roles("risk_manager", "analyst", api_key_scope="score")],
)
def score(
    request: ScoreRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> ScoreResponse:
    """Return an aggregate calibrated default probability for one applicant."""
    try:
        cost_settings = current_cost_settings(session)
        result = scoring_service.score(request, cost_settings.threshold)
        record_predictions(
            session,
            user,
            model_loader.metadata,
            request.applicant,
            [result],
            "single",
        )
        session.commit()
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/predict",
    response_model=ScoreResponse,
    name="predict_form_applicant",
    summary="Score an applicant with the research form model",
    description=(
        "Scores the validated 14-field form with a separate research candidate. "
        "This model is not approved for lending decisions."
    ),
    dependencies=[require_roles("risk_manager", "analyst", api_key_scope="score")],
)
def predict_form_applicant(
    payload: FormScoreRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> ScoreResponse:
    """Score one validated form applicant with the compact research model."""
    applicant = payload.applicant.model_dump()
    try:
        result = form_scoring_service.score(
            ScoreRequest(variant=payload.variant, applicant=applicant)
        )
        record_predictions(
            session,
            user,
            form_model_loader.metadata,
            applicant,
            [result],
            "single",
        )
        session.commit()
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/predict/compare",
    response_model=ScoreCompareResponse,
    dependencies=[require_roles("risk_manager", "analyst", api_key_scope="score")],
)
def compare_form_applicant(
    payload: FormCompareRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> ScoreCompareResponse:
    applicant = payload.applicant.model_dump()
    result = form_scoring_service.compare(applicant)
    record_predictions(session, user, form_model_loader.metadata, applicant,
                       [result.standard, result.thin_file], "compare")
    session.commit()
    return result


@app.post(
    "/score/compare",
    response_model=ScoreCompareResponse,
    name="score_compare",
    summary="Compare standard and thin-file scores",
    dependencies=[require_roles("risk_manager", "analyst", api_key_scope="score")],
)
def score_compare(
    request: ScoreCompareRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> ScoreCompareResponse:
    """Return scores from both model variants for the same applicant."""
    try:
        cost_settings = current_cost_settings(session)
        result = scoring_service.compare(request.applicant, cost_settings.threshold)
        record_predictions(
            session,
            user,
            model_loader.metadata,
            request.applicant,
            [result.standard, result.thin_file],
            "compare",
        )
        session.commit()
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/score/batch",
    response_model=BatchScoreResponse,
    name="score_batch",
    summary="Score a batch of applicants",
    dependencies=[require_roles("risk_manager", "analyst", api_key_scope="batch")],
)
def score_batch(
    payload: BatchScoreRequest,
    http_request: Request,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> BatchScoreResponse:
    """Score one to 100 applicants with the requested model variant."""
    try:
        cost_settings = current_cost_settings(session)
        result = scoring_service.score_batch(payload, cost_settings.threshold)
        now = datetime.now(timezone.utc)
        batch_job = BatchJob(
            user_id=user.id,
            status="completed",
            total_count=len(result.results),
            success_count=len(result.results),
            failure_count=0,
            completed_at=now,
        )
        session.add(batch_job)
        session.flush()
        record_audit_event(
            session,
            http_request,
            action="batch.scoring.succeeded",
            target=str(batch_job.id),
            user_id=user.id,
            details={
                "variant": payload.variant,
                "applicant_count": len(payload.applicants),
            },
        )
        model_versions: dict[str, ModelVersion] = {}
        for applicant, prediction in zip(payload.applicants, result.results):
            record_predictions(
                session,
                user,
                model_loader.metadata,
                applicant,
                [prediction],
                "batch",
                batch_job_id=batch_job.id,
                model_versions=model_versions,
            )
        session.commit()
        return result
    except ValueError as exc:
        record_audit_event(
            session,
            http_request,
            action="batch.scoring.failed",
            target="batch",
            user_id=user.id,
            details={
                "variant": payload.variant,
                "applicant_count": len(payload.applicants),
            },
        )
        session.commit()
        raise HTTPException(status_code=422, detail=str(exc)) from exc


validate_route_permissions(app.routes)
