"""API v1 routes for /me and /organizations."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_principal
from app.core.security import Principal
from app.db.session import get_db
from app.modules.organizations import service
from app.modules.organizations.schemas import (
    MeResponse,
    OrganizationCreate,
    OrganizationRead,
    PaginatedOrganizationsResponse,
)

router = APIRouter(tags=["organizations"])


@router.get("/me", response_model=MeResponse, status_code=status.HTTP_200_OK)
def read_me(
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> MeResponse:
    """Return the verified caller identity and organization memberships."""
    return service.get_me(db, principal=principal)


@router.get(
    "/organizations",
    response_model=PaginatedOrganizationsResponse,
    status_code=status.HTTP_200_OK,
)
def list_organizations(
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedOrganizationsResponse:
    """List only organizations the verified caller belongs to."""
    return service.list_my_organizations(
        db, principal=principal, limit=limit, offset=offset
    )


@router.post(
    "/organizations",
    response_model=OrganizationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_organization(
    request: Request,
    payload: OrganizationCreate,
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> OrganizationRead:
    """Create a new organization and assign the caller as owner."""
    request_id: str | None = getattr(request.state, "request_id", None)
    return service.create_organization(
        db,
        principal=principal,
        payload=payload,
        request_id=request_id,
    )
