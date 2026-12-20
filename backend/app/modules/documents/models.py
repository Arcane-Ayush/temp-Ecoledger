"""ORM model for tenant-scoped document metadata and storage pointers."""

from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    desc,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class DocumentStatus(StrEnum):
    """Lifecycle status of an uploaded source document."""

    RECEIVED = "received"
    SCREENED = "screened"
    EXTRACTED = "extracted"
    CHECKED = "checked"
    IN_REVIEW = "in_review"
    FAILED = "failed"
    ARCHIVED = "archived"


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Uploaded document metadata bound strictly to an organization and installation."""

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_documents_org_id"),
        UniqueConstraint("organization_id", "source_sha256", name="uq_documents_org_sha256"),
        UniqueConstraint("storage_key", name="uq_documents_storage_key"),
        ForeignKeyConstraint(
            ["organization_id", "installation_id"],
            ["installations.organization_id", "installations.id"],
            ondelete="RESTRICT",
            name="fk_documents_org_installation",
        ),
        CheckConstraint("length(btrim(document_type)) > 0", name="document_type_not_blank"),
        CheckConstraint(
            "length(btrim(original_filename)) > 0 AND length(original_filename) <= 255",
            name="original_filename_valid",
        ),
        CheckConstraint("length(btrim(content_type)) > 0", name="content_type_not_blank"),
        CheckConstraint("byte_size > 0", name="byte_size_positive"),
        CheckConstraint(
            "page_count IS NULL OR page_count > 0",
            name="page_count_positive",
        ),
        CheckConstraint("source_sha256 ~ '^[a-f0-9]{64}$'", name="source_sha256_hex"),
        CheckConstraint("length(btrim(storage_key)) > 0", name="storage_key_not_blank"),
        CheckConstraint(
            "status IN ("
            "'received','screened','extracted','checked','in_review','failed','archived'"
            ")",
            name="valid_status",
        ),
        Index(
            "ix_documents_org_created",
            "organization_id",
            desc("created_at"),
            "id",
        ),
        Index(
            "ix_documents_org_installation",
            "organization_id",
            "installation_id",
            desc("created_at"),
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    installation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    uploaded_by_user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    document_type: Mapped[str] = mapped_column(Text, nullable=False)
    original_filename: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    byte_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'received'")
    )
    retention_hold: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
