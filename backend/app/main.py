"""CreditLens FastAPI application."""

import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session

from .db.models import BatchJob, ModelVersion, User
from .db.session import get_session
from .routers.auth import router as auth_router
from .routers.history import router as history_router
from .routers.model_info import router as model_info_router
from .routers.settings import router as settings_router
from .schemas.score import (
    BatchScoreRequest,
    BatchScoreResponse,
    ScoreCompareRequest,
    ScoreCompareResponse,
    ScoreRequest,
    ScoreResponse,
)
from .security.auth import get_current_user
from .security.authorization import (
    public_endpoint,
    require_roles,
    validate_route_permissions,
)
from .services.history import record_predictions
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
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Accept", "Authorization", "Content-Type"],
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
model_loader = ModelLoader(PROJECT_ROOT / "models" / "v1")
scoring_service = ScoringService(model_loader)
app.state.model_loader = model_loader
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
    """Load only integrity-verified model artifacts before serving requests."""
    model_loader.load()


@app.get("/health", dependencies=[public_endpoint()])
def health() -> dict[str, str]:
    """Report API availability without loading applicant data or models."""
    return {"status": "ok", "service": "creditlens-api"}


@app.post(
    "/score",
    response_model=ScoreResponse,
    name="score",
    summary="Score an applicant's credit risk",
    description="Accepts an applicant's data and returns a credit risk score.",
    dependencies=[require_roles("risk_manager", "analyst")],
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
    "/score/compare",
    response_model=ScoreCompareResponse,
    name="score_compare",
    summary="Compare standard and thin-file scores",
    dependencies=[require_roles("risk_manager", "analyst")],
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
    dependencies=[require_roles("risk_manager", "analyst")],
)
def score_batch(
    request: BatchScoreRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> BatchScoreResponse:
    """Score one to 100 applicants with the requested model variant."""
    try:
        cost_settings = current_cost_settings(session)
        result = scoring_service.score_batch(request, cost_settings.threshold)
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
        model_versions: dict[str, ModelVersion] = {}
        for applicant, prediction in zip(request.applicants, result.results):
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
        raise HTTPException(status_code=422, detail=str(exc)) from exc


validate_route_permissions(app.routes)
