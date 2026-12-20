"""API v1 routes for organization-scoped installations."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import OrgContext, require_org_member, require_org_role
from app.db.session import get_db
from app.modules.installations import service
from app.modules.installations.schemas import (
    InstallationCreate,
    InstallationRead,
    PaginatedInstallationsResponse,
)
from app.modules.organizations.models import OrganizationRole

router = APIRouter(
    prefix="/organizations/{org_id}/installations",
    tags=["installations"],
)


@router.get(
    "",
    response_model=PaginatedInstallationsResponse,
    status_code=status.HTTP_200_OK,
)
def list_installations(
    ctx: Annotated[OrgContext, Depends(require_org_member)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedInstallationsResponse:
    """List installations belonging to the authorized organization."""
    return service.list_installations(
        db,
        organization_id=ctx.organization_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=InstallationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_installation(
    request: Request,
    payload: InstallationCreate,
    ctx: Annotated[
        OrgContext,
        Depends(require_org_role(OrganizationRole.OWNER, OrganizationRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> InstallationRead:
    """Create a manufacturing installation (owner or admin role required)."""
    request_id: str | None = getattr(request.state, "request_id", None)
    return service.create_installation(
        db,
        organization_id=ctx.organization_id,
        principal=ctx.principal,
        payload=payload,
        request_id=request_id,
    )


@router.get(
    "/{installation_id}",
    response_model=InstallationRead,
    status_code=status.HTTP_200_OK,
)
def get_installation(
    installation_id: Annotated[UUID, Path(description="Target installation UUID")],
    ctx: Annotated[OrgContext, Depends(require_org_member)],
    db: Annotated[Session, Depends(get_db)],
) -> InstallationRead:
    """Fetch a single installation strictly within the caller's organization."""
    return service.get_installation(
        db,
        organization_id=ctx.organization_id,
        installation_id=installation_id,
    )
