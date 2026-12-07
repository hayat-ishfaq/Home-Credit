"""CreditLens FastAPI application."""

from fastapi import FastAPI
from pathlib import Path

from .services.model_loader import ModelLoader

app = FastAPI(
    title="CreditLens API",
    version="1.0.0",
    description="Decision-support API for Home Credit default-risk scoring.",
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
model_loader = ModelLoader(PROJECT_ROOT / "models" / "v1")


@app.on_event("startup")
def load_verified_models() -> None:
    """Load only integrity-verified model artifacts before serving requests."""
    model_loader.load()


@app.get("/health")
def health() -> dict[str, str]:
    """Report API availability without loading applicant data or models."""
    return {"status": "ok", "service": "creditlens-api"}
