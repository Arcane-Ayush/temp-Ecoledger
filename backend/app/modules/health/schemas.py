"""Pydantic response schemas for health and readiness checks."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness response; deliberately omits internal configuration details."""

    status: str
    environment: str


class ReadinessResponse(BaseModel):
    """Readiness response confirming database connectivity."""

    status: str
    database: str
