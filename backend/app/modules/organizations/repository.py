"""Database queries and persistence for organizations and memberships."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRole,
)


def list_memberships_for_user(
    db: Session,
    *,
    user_id: UUID,
) -> list[tuple[OrganizationMembership, Organization]]:
    """Return all organizations and roles belonging to the verified user."""
    stmt = (
        select(OrganizationMembership, Organization)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(OrganizationMembership.user_id == user_id)
        .order_by(Organization.created_at.desc(), Organization.id.asc())
    )
    return list(db.execute(stmt).tuples().all())


def list_organizations_for_user(
    db: Session,
    *,
    user_id: UUID,
    limit: int,
    offset: int,
) -> tuple[list[tuple[Organization, OrganizationMembership]], int]:
    """Return bounded paginated organizations for the verified user."""
    total_stmt = (
        select(func.count())
        .select_from(OrganizationMembership)
        .where(OrganizationMembership.user_id == user_id)
    )
    total = int(db.execute(total_stmt).scalar_one())

    items_stmt = (
        select(Organization, OrganizationMembership)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(OrganizationMembership.user_id == user_id)
        .order_by(Organization.created_at.desc(), Organization.id.asc())
        .limit(limit)
        .offset(offset)
    )
    rows = list(db.execute(items_stmt).tuples().all())
    return rows, total


def create_organization_with_owner(
    db: Session,
    *,
    name: str,
    owner_user_id: UUID,
) -> tuple[Organization, OrganizationMembership]:
    """Create a new organization and assign the creator as its owner."""
    org = Organization(name=name)
    db.add(org)
    db.flush()

    membership = OrganizationMembership(
        organization_id=org.id,
        user_id=owner_user_id,
        role=OrganizationRole.OWNER.value,
    )
    db.add(membership)
    db.flush()
    return org, membership
