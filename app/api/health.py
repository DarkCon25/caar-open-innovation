"""Health-check endpoint for local monitoring and startup verification."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import settings


router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    application: str
    environment: str
    version: str
    mode: str


@router.get("/health", response_model=HealthResponse, summary="Application health check")
def health_check() -> HealthResponse:
    """Return basic process status; this is not a production readiness probe."""

    return HealthResponse(
        status="ok",
        application=settings.app_name,
        environment=settings.app_env,
        version=settings.app_version,
        mode="academic prototype",
    )
