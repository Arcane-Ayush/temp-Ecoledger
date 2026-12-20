"""Pydantic request/response contracts for identity, organizations, and memberships."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.organizations.models import OrganizationRole


class MembershipSummary(BaseModel):
    """Caller's membership in one organization."""

    model_config = ConfigDict(from_attributes=True)

    organization_id: UUID
    organization_name: str
    role: OrganizationRole


class MeResponse(BaseModel):
    """Verified caller identity and authorized organization memberships."""

    user_id: UUID
    email: str | None = None
    memberships: list[MembershipSummary]


class OrganizationCreate(BaseModel):
    """Payload to register a new tenant organization."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def strip_and_check_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Organization name must not be blank.")
        return cleaned


class OrganizationRead(BaseModel):
    """Public representation of a tenant organization."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    role: OrganizationRole
    created_at: datetime
    updated_at: datetime


class PaginatedOrganizationsResponse(BaseModel):
    """Bounded paginated list of organizations the caller belongs to."""

    items: list[OrganizationRead]
    total: int
    limit: int
    offset: int
