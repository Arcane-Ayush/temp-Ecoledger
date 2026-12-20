"""ORM models for customer organizations and user memberships."""

from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class OrganizationRole(StrEnum):
    """Approved tenant-scoped roles ordered conceptually by privilege."""

    OWNER = "owner"
    ADMIN = "admin"
    REVIEWER = "reviewer"
    MEMBER = "member"


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tenant/customer company boundary."""

    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
    )

    name: Mapped[str] = mapped_column(Text, nullable=False)


class OrganizationMembership(TimestampMixin, Base):
    """Maps an external auth user_id to an organization with one role."""

    __tablename__ = "organization_memberships"
    __table_args__ = (
        CheckConstraint(
            "role IN ('owner', 'admin', 'reviewer', 'member')",
            name="valid_role",
        ),
        Index("ix_organization_memberships_user_org", "user_id", "organization_id"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )
    role: Mapped[str] = mapped_column(Text, nullable=False)
