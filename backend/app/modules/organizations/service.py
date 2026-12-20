"""Business logic for identity profile and organization lifecycle."""

from sqlalchemy.orm import Session

from app.core.security import Principal
from app.modules.evidence.repository import record_audit_event
from app.modules.jobs.models import ActorType
from app.modules.organizations import repository
from app.modules.organizations.models import OrganizationRole
from app.modules.organizations.schemas import (
    MembershipSummary,
    MeResponse,
    OrganizationCreate,
    OrganizationRead,
    PaginatedOrganizationsResponse,
)


def get_me(db: Session, *, principal: Principal) -> MeResponse:
    """Build verified user profile with authorized organization memberships."""
    rows = repository.list_memberships_for_user(db, user_id=principal.user_id)
    memberships = [
        MembershipSummary(
            organization_id=org.id,
            organization_name=org.name,
            role=OrganizationRole(membership.role),
        )
        for membership, org in rows
    ]
    return MeResponse(
        user_id=principal.user_id,
        email=principal.email,
        memberships=memberships,
    )


def list_my_organizations(
    db: Session,
    *,
    principal: Principal,
    limit: int,
    offset: int,
) -> PaginatedOrganizationsResponse:
    """List organizations the caller belongs to with bounded pagination."""
    rows, total = repository.list_organizations_for_user(
        db, user_id=principal.user_id, limit=limit, offset=offset
    )
    items = [
        OrganizationRead(
            id=org.id,
            name=org.name,
            role=OrganizationRole(membership.role),
            created_at=org.created_at,
            updated_at=org.updated_at,
        )
        for org, membership in rows
    ]
    return PaginatedOrganizationsResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def create_organization(
    db: Session,
    *,
    principal: Principal,
    payload: OrganizationCreate,
    request_id: str | None = None,
) -> OrganizationRead:
    """Create a new organization, attach owner membership, and log an audit event."""
    org, membership = repository.create_organization_with_owner(
        db,
        name=payload.name,
        owner_user_id=principal.user_id,
    )
    record_audit_event(
        db,
        organization_id=org.id,
        actor_type=ActorType.USER,
        actor_id=str(principal.user_id),
        action="organization.created",
        target_type="organization",
        target_id=org.id,
        request_id=request_id,
        details={"role": membership.role},
    )
    return OrganizationRead(
        id=org.id,
        name=org.name,
        role=OrganizationRole(membership.role),
        created_at=org.created_at,
        updated_at=org.updated_at,
    )
