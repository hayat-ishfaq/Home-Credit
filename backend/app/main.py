"""CreditLens FastAPI application."""

from fastapi import FastAPI, HTTPException
from pathlib import Path

from .services.model_loader import ModelLoader
from .routers.auth import router as auth_router
from .schemas.score import (
    BatchScoreRequest,
    BatchScoreResponse,
    ScoreCompareRequest,
    ScoreCompareResponse,
    ScoreRequest,
    ScoreResponse,
)
from .services.scoring import ScoringService

app = FastAPI(
    title="CreditLens API",
    version="1.0.0",
    description="Decision-support API for Home Credit default-risk scoring.",
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
model_loader = ModelLoader(PROJECT_ROOT / "models" / "v1")
scoring_service = ScoringService(model_loader)
app.include_router(auth_router)


@app.on_event("startup")
def load_verified_models() -> None:
    """Load only integrity-verified model artifacts before serving requests."""
    model_loader.load()


@app.get("/health")
def health() -> dict[str, str]:
    """Report API availability without loading applicant data or models."""
    return {"status": "ok", "service": "creditlens-api"}


@app.post(
    "/score",
    response_model=ScoreResponse,
    name="score",
    summary="Score an applicant's credit risk",
    description="Accepts an applicant's data and returns a credit risk score.",
)
def score(request: ScoreRequest) -> ScoreResponse:
    """Return an aggregate calibrated default probability for one applicant."""
    try:
        return scoring_service.score(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/score/compare",
    response_model=ScoreCompareResponse,
    name="score_compare",
    summary="Compare standard and thin-file scores",
)
def score_compare(request: ScoreCompareRequest) -> ScoreCompareResponse:
    """Return scores from both model variants for the same applicant."""
    try:
        return scoring_service.compare(request.applicant)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/score/batch",
    response_model=BatchScoreResponse,
    name="score_batch",
    summary="Score a batch of applicants",
)
def score_batch(request: BatchScoreRequest) -> BatchScoreResponse:
    """Score one to 100 applicants with the requested model variant."""
    try:
        return scoring_service.score_batch(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
