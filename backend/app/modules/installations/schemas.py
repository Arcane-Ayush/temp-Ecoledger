"""Pydantic request/response contracts for tenant-scoped installations."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InstallationCreate(BaseModel):
    """Payload to register a physical manufacturing facility under an organization."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    sector: str | None = Field(default=None, max_length=100)
    country_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Installation name must not be blank.")
        return cleaned

    @field_validator("sector")
    @classmethod
    def normalize_sector(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class InstallationRead(BaseModel):
    """Public representation of a manufacturing installation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    sector: str | None
    country_code: str | None
    created_at: datetime
    updated_at: datetime


class PaginatedInstallationsResponse(BaseModel):
    """Bounded paginated list of installations in one organization."""

    items: list[InstallationRead]
    total: int
    limit: int
    offset: int
