"""ORM model for tenant-owned manufacturing installations."""

from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Installation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Physical manufacturing plant belonging to a single organization."""

    __tablename__ = "installations"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_installations_org_id"),
        UniqueConstraint("organization_id", "name", name="uq_installations_org_name"),
        CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        CheckConstraint(
            "country_code IS NULL OR country_code ~ '^[A-Z]{2}$'",
            name="country_code_iso2",
        ),
        Index(
            "ix_installations_org_created",
            "organization_id",
            desc("created_at"),
            "id",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    sector: Mapped[str | None] = mapped_column(Text, nullable=True)
    country_code: Mapped[str | None] = mapped_column(CHAR(2), nullable=True)
