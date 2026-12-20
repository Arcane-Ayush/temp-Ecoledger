"""Core tenancy, installations, documents, processing jobs, and audit tables.

Revision ID: 0001_core_tenancy_docs_jobs
Revises:
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_core_tenancy_docs_jobs"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        sa.PrimaryKeyConstraint("id", name="pk_organizations"),
    )

    op.create_table(
        "organization_memberships",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('owner', 'admin', 'reviewer', 'member')",
            name="valid_role",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_organization_memberships_organization_id_organizations",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("organization_id", "user_id", name="pk_organization_memberships"),
    )
    op.create_index(
        "ix_organization_memberships_user_org",
        "organization_memberships",
        ["user_id", "organization_id"],
        unique=False,
    )

    op.create_table(
        "installations",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("sector", sa.Text(), nullable=True),
        sa.Column("country_code", sa.CHAR(length=2), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "country_code IS NULL OR country_code ~ '^[A-Z]{2}$'",
            name="country_code_iso2",
        ),
        sa.CheckConstraint("length(btrim(name)) > 0", name="name_not_blank"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_installations_organization_id_organizations",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_installations"),
        sa.UniqueConstraint("organization_id", "id", name="uq_installations_org_id"),
        sa.UniqueConstraint("organization_id", "name", name="uq_installations_org_name"),
    )
    op.create_index(
        "ix_installations_org_created",
        "installations",
        ["organization_id", sa.text("created_at DESC"), "id"],
        unique=False,
    )

    op.create_table(
        "documents",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("installation_id", sa.Uuid(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("document_type", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("byte_size", sa.BigInteger(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("source_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'received'"),
            nullable=False,
        ),
        sa.Column(
            "retention_hold",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("byte_size > 0", name="byte_size_positive"),
        sa.CheckConstraint(
            "length(btrim(content_type)) > 0",
            name="content_type_not_blank",
        ),
        sa.CheckConstraint(
            "length(btrim(document_type)) > 0",
            name="document_type_not_blank",
        ),
        sa.CheckConstraint(
            "length(btrim(original_filename)) > 0 AND length(original_filename) <= 255",
            name="original_filename_valid",
        ),
        sa.CheckConstraint(
            "page_count IS NULL OR page_count > 0",
            name="page_count_positive",
        ),
        sa.CheckConstraint(
            "source_sha256 ~ '^[a-f0-9]{64}$'",
            name="source_sha256_hex",
        ),
        sa.CheckConstraint(
            "length(btrim(storage_key)) > 0",
            name="storage_key_not_blank",
        ),
        sa.CheckConstraint(
            "status IN ('received','screened','extracted','checked','in_review','failed','archived')",
            name="valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "installation_id"],
            ["installations.organization_id", "installations.id"],
            name="fk_documents_org_installation",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_documents"),
        sa.UniqueConstraint("organization_id", "id", name="uq_documents_org_id"),
        sa.UniqueConstraint("organization_id", "source_sha256", name="uq_documents_org_sha256"),
        sa.UniqueConstraint("storage_key", name="uq_documents_storage_key"),
    )
    op.create_index(
        "ix_documents_org_created",
        "documents",
        ["organization_id", sa.text("created_at DESC"), "id"],
        unique=False,
    )
    op.create_index(
        "ix_documents_org_installation",
        "documents",
        ["organization_id", "installation_id", sa.text("created_at DESC")],
        unique=False,
    )

    op.create_table(
        "processing_jobs",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("job_type", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Text(),
            server_default=sa.text("'queued'"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "attempt_count >= 0",
            name="attempt_count_non_negative",
        ),
        sa.CheckConstraint(
            "length(btrim(idempotency_key)) > 0",
            name="idempotency_key_not_blank",
        ),
        sa.CheckConstraint(
            "job_type IN ('ingest_preview', 'extract_and_validate')",
            name="valid_job_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued','received','screened','read','checked','in_review','waiting_for_ocr','failed','cancelled')",
            name="valid_status",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "document_id"],
            ["documents.organization_id", "documents.id"],
            name="fk_processing_jobs_org_document",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_processing_jobs"),
        sa.UniqueConstraint("organization_id", "id", name="uq_processing_jobs_org_id"),
        sa.UniqueConstraint(
            "organization_id",
            "document_id",
            "idempotency_key",
            name="uq_processing_jobs_idempotency",
        ),
    )
    op.create_index(
        "ix_processing_jobs_org_doc",
        "processing_jobs",
        ["organization_id", "document_id", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_processing_jobs_org_status_updated",
        "processing_jobs",
        ["organization_id", "status", "updated_at"],
        unique=False,
    )

    op.create_table(
        "job_events",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.Text(), nullable=True),
        sa.Column("to_status", sa.Text(), nullable=False),
        sa.Column("actor_type", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Text(), nullable=False),
        sa.Column("reason_code", sa.Text(), nullable=True),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(btrim(actor_id)) > 0",
            name="actor_id_not_blank",
        ),
        sa.CheckConstraint(
            "length(btrim(to_status)) > 0",
            name="to_status_not_blank",
        ),
        sa.CheckConstraint(
            "actor_type IN ('user', 'system', 'worker')",
            name="valid_actor_type",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "job_id"],
            ["processing_jobs.organization_id", "processing_jobs.id"],
            name="fk_job_events_org_job",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_job_events"),
    )
    op.create_index(
        "ix_job_events_org_job_created",
        "job_events",
        ["organization_id", "job_id", sa.text("created_at ASC")],
        unique=False,
    )

    op.create_table(
        "audit_events",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("actor_type", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("target_type", sa.Text(), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=True),
        sa.Column("request_id", sa.Text(), nullable=True),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(btrim(action)) > 0",
            name="action_not_blank",
        ),
        sa.CheckConstraint(
            "length(btrim(actor_id)) > 0",
            name="actor_id_not_blank",
        ),
        sa.CheckConstraint(
            "length(btrim(target_type)) > 0",
            name="target_type_not_blank",
        ),
        sa.CheckConstraint(
            "actor_type IN ('user', 'system', 'worker')",
            name="valid_actor_type",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_audit_events_organization_id_organizations",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_events"),
    )
    op.create_index(
        "ix_audit_events_org_created",
        "audit_events",
        ["organization_id", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_audit_events_org_target",
        "audit_events",
        ["organization_id", "target_type", "target_id", sa.text("created_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_audit_events_org_target", table_name="audit_events")
    op.drop_index("ix_audit_events_org_created", table_name="audit_events")
    op.drop_table("audit_events")

    op.drop_index("ix_job_events_org_job_created", table_name="job_events")
    op.drop_table("job_events")

    op.drop_index("ix_processing_jobs_org_status_updated", table_name="processing_jobs")
    op.drop_index("ix_processing_jobs_org_doc", table_name="processing_jobs")
    op.drop_table("processing_jobs")

    op.drop_index("ix_documents_org_installation", table_name="documents")
    op.drop_index("ix_documents_org_created", table_name="documents")
    op.drop_table("documents")

    op.drop_index("ix_installations_org_created", table_name="installations")
    op.drop_table("installations")

    op.drop_index("ix_organization_memberships_user_org", table_name="organization_memberships")
    op.drop_table("organization_memberships")

    op.drop_table("organizations")
