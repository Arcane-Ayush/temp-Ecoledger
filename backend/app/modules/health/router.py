"""Liveness (/healthz) and database readiness (/readyz) routes."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.modules.health.schemas import HealthResponse, ReadinessResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=HealthResponse, status_code=status.HTTP_200_OK)
def healthz(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Public liveness probe without database or secret exposure."""
    return HealthResponse(status="ok", environment=settings.app_env)


@router.get("/readyz", response_model=ReadinessResponse, status_code=status.HTTP_200_OK)
def readyz(db: Annotated[Session, Depends(get_db)]) -> ReadinessResponse:
    """Verify PostgreSQL connectivity without exposing connection details."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.warning("Readiness database check failed: %s", type(exc).__name__)
        raise AppError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_UNAVAILABLE",
            message="Database dependency is not ready.",
        ) from None
    return ReadinessResponse(status="ready", database="ok")
