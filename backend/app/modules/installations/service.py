"""Business logic for tenant-scoped installations."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import Principal
from app.modules.evidence.repository import record_audit_event
from app.modules.installations import repository
from app.modules.installations.schemas import (
    InstallationCreate,
    InstallationRead,
    PaginatedInstallationsResponse,
)
from app.modules.jobs.models import ActorType


def list_installations(
    db: Session,
    *,
    organization_id: UUID,
    limit: int,
    offset: int,
) -> PaginatedInstallationsResponse:
    """List installations within the authorized organization."""
    rows, total = repository.list_by_organization(
        db,
        organization_id=organization_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedInstallationsResponse(
        items=[InstallationRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_installation(
    db: Session,
    *,
    organization_id: UUID,
    installation_id: UUID,
) -> InstallationRead:
    """Return one installation or raise 404 if absent or in another tenant."""
    row = repository.get_by_id_for_organization(
        db,
        organization_id=organization_id,
        installation_id=installation_id,
    )
    if row is None:
        raise AppError(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message="The requested resource was not found or is not accessible.",
        )
    return InstallationRead.model_validate(row)


def create_installation(
    db: Session,
    *,
    organization_id: UUID,
    principal: Principal,
    payload: InstallationCreate,
    request_id: str | None = None,
) -> InstallationRead:
    """Create an installation under organization_id and record an audit event."""
    row = repository.create_for_organization(
        db,
        organization_id=organization_id,
        name=payload.name,
        sector=payload.sector,
        country_code=payload.country_code,
    )
    record_audit_event(
        db,
        organization_id=organization_id,
        actor_type=ActorType.USER,
        actor_id=str(principal.user_id),
        action="installation.created",
        target_type="installation",
        target_id=row.id,
        request_id=request_id,
        details={"sector": row.sector, "country_code": row.country_code},
    )
    return InstallationRead.model_validate(row)
