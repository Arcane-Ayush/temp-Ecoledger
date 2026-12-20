"""ORM models for durable document processing jobs and append-only state events."""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    asc,
    desc,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin


class JobType(StrEnum):
    """Supported asynchronous document processing job types."""

    INGEST_PREVIEW = "ingest_preview"
    EXTRACT_AND_VALIDATE = "extract_and_validate"


class JobStatus(StrEnum):
    """Deterministic processing job states."""

    QUEUED = "queued"
    RECEIVED = "received"
    SCREENED = "screened"
    READ = "read"
    CHECKED = "checked"
    IN_REVIEW = "in_review"
    WAITING_FOR_OCR = "waiting_for_ocr"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ActorType(StrEnum):
    """Origin of a job transition or audit event."""

    USER = "user"
    SYSTEM = "system"
    WORKER = "worker"


class ProcessingJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Durable, idempotent processing job attached to one tenant document."""

    __tablename__ = "processing_jobs"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_processing_jobs_org_id"),
        UniqueConstraint(
            "organization_id",
            "document_id",
            "idempotency_key",
            name="uq_processing_jobs_idempotency",
        ),
        ForeignKeyConstraint(
            ["organization_id", "document_id"],
            ["documents.organization_id", "documents.id"],
            ondelete="RESTRICT",
            name="fk_processing_jobs_org_document",
        ),
        CheckConstraint(
            "job_type IN ('ingest_preview', 'extract_and_validate')",
            name="valid_job_type",
        ),
        CheckConstraint(
            "status IN ("
            "'queued','received','screened','read','checked','in_review',"
            "'waiting_for_ocr','failed','cancelled'"
            ")",
            name="valid_status",
        ),
        CheckConstraint("length(btrim(idempotency_key)) > 0", name="idempotency_key_not_blank"),
        CheckConstraint("attempt_count >= 0", name="attempt_count_non_negative"),
        Index(
            "ix_processing_jobs_org_doc",
            "organization_id",
            "document_id",
            desc("created_at"),
        ),
        Index(
            "ix_processing_jobs_org_status_updated",
            "organization_id",
            "status",
            "updated_at",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    document_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    job_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'queued'")
    )
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False)
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class JobEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Append-only transition log for processing jobs."""

    __tablename__ = "job_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "job_id"],
            ["processing_jobs.organization_id", "processing_jobs.id"],
            ondelete="RESTRICT",
            name="fk_job_events_org_job",
        ),
        CheckConstraint(
            "actor_type IN ('user', 'system', 'worker')",
            name="valid_actor_type",
        ),
        CheckConstraint("length(btrim(actor_id)) > 0", name="actor_id_not_blank"),
        CheckConstraint("length(btrim(to_status)) > 0", name="to_status_not_blank"),
        Index(
            "ix_job_events_org_job_created",
            "organization_id",
            "job_id",
            asc("created_at"),
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    job_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    from_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    to_status: Mapped[str] = mapped_column(Text, nullable=False)
    actor_type: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[str] = mapped_column(Text, nullable=False)
    reason_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
