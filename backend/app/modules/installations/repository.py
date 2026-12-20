"""Database queries and persistence for tenant-scoped installations."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.installations.models import Installation


def list_by_organization(
    db: Session,
    *,
    organization_id: UUID,
    limit: int,
    offset: int,
) -> tuple[list[Installation], int]:
    """Return bounded paginated installations belonging strictly to organization_id."""
    total_stmt = (
        select(func.count())
        .select_from(Installation)
        .where(Installation.organization_id == organization_id)
    )
    total = int(db.execute(total_stmt).scalar_one())

    items_stmt = (
        select(Installation)
        .where(Installation.organization_id == organization_id)
        .order_by(Installation.created_at.desc(), Installation.id.asc())
        .limit(limit)
        .offset(offset)
    )
    items = list(db.execute(items_stmt).scalars().all())
    return items, total


def get_by_id_for_organization(
    db: Session,
    *,
    organization_id: UUID,
    installation_id: UUID,
) -> Installation | None:
    """Fetch a single installation only if it belongs to organization_id."""
    stmt = select(Installation).where(
        Installation.organization_id == organization_id,
        Installation.id == installation_id,
    )
    return db.execute(stmt).scalar_one_or_none()


def create_for_organization(
    db: Session,
    *,
    organization_id: UUID,
    name: str,
    sector: str | None,
    country_code: str | None,
) -> Installation:
    """Insert an installation for organization_id, mapping duplicate names to 409."""
    installation = Installation(
        organization_id=organization_id,
        name=name,
        sector=sector,
        country_code=country_code,
    )
    try:
        with db.begin_nested():
            db.add(installation)
            db.flush()
    except IntegrityError as exc:
        raise AppError(
            status_code=409,
            code="INSTALLATION_NAME_CONFLICT",
            message="An installation with this name already exists in the organization.",
        ) from exc
    return installation
