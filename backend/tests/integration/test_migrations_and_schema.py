"""PostgreSQL integration tests for Alembic schema, drift, and tenant FK invariants."""

from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.db.models  # noqa: F401
from app.db.base import Base
from app.modules.documents.models import Document
from app.modules.evidence.models import AuditEvent
from app.modules.installations.models import Installation
from app.modules.jobs.models import JobEvent, ProcessingJob
from app.modules.organizations.models import Organization, OrganizationMembership

EXPECTED_STAGE1_TABLES = {
    "alembic_version",
    "organizations",
    "organization_memberships",
    "installations",
    "documents",
    "processing_jobs",
    "job_events",
    "audit_events",
}


def test_expected_tables_exist(db_engine: Engine) -> None:
    inspector = inspect(db_engine)
    assert EXPECTED_STAGE1_TABLES.issubset(set(inspector.get_table_names()))


def test_alembic_schema_has_no_orm_drift(db_engine: Engine) -> None:
    with db_engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        diff = compare_metadata(ctx, Base.metadata)
    assert diff == [], f"Schema drift detected between ORM and Alembic: {diff}"


def test_composite_fk_blocks_cross_tenant_document_to_installation_link(
    db_session: Session,
) -> None:
    org_a = Organization(name="Org Alpha")
    org_b = Organization(name="Org Beta")
    db_session.add_all([org_a, org_b])
    db_session.flush()

    install_b = Installation(
        organization_id=org_b.id,
        name="Beta Plant",
        sector="iron_and_steel",
        country_code="IN",
    )
    db_session.add(install_b)
    db_session.flush()

    cross_tenant_doc = Document(
        organization_id=org_a.id,
        installation_id=install_b.id,
        uploaded_by_user_id=uuid4(),
        document_type="fuel_invoice",
        original_filename="invoice.pdf",
        content_type="application/pdf",
        byte_size=1024,
        page_count=1,
        source_sha256="a" * 64,
        storage_key=f"orgs/{org_a.id}/docs/{uuid4()}.pdf",
    )
    db_session.add(cross_tenant_doc)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_sha256_uniqueness_is_per_tenant_not_global(db_session: Session) -> None:
    org_a = Organization(name="Tenant One")
    org_b = Organization(name="Tenant Two")
    db_session.add_all([org_a, org_b])
    db_session.flush()

    inst_a = Installation(organization_id=org_a.id, name="Plant A")
    inst_b = Installation(organization_id=org_b.id, name="Plant B")
    db_session.add_all([inst_a, inst_b])
    db_session.flush()

    shared_hash = "b" * 64
    user_id = uuid4()

    doc_a = Document(
        organization_id=org_a.id,
        installation_id=inst_a.id,
        uploaded_by_user_id=user_id,
        document_type="fuel_invoice",
        original_filename="bill.pdf",
        content_type="application/pdf",
        byte_size=512,
        source_sha256=shared_hash,
        storage_key=f"orgs/{org_a.id}/docs/{uuid4()}.pdf",
    )
    doc_b = Document(
        organization_id=org_b.id,
        installation_id=inst_b.id,
        uploaded_by_user_id=user_id,
        document_type="fuel_invoice",
        original_filename="bill.pdf",
        content_type="application/pdf",
        byte_size=512,
        source_sha256=shared_hash,
        storage_key=f"orgs/{org_b.id}/docs/{uuid4()}.pdf",
    )
    db_session.add_all([doc_a, doc_b])
    db_session.flush()

    duplicate_in_a = Document(
        organization_id=org_a.id,
        installation_id=inst_a.id,
        uploaded_by_user_id=user_id,
        document_type="fuel_invoice",
        original_filename="bill_copy.pdf",
        content_type="application/pdf",
        byte_size=512,
        source_sha256=shared_hash,
        storage_key=f"orgs/{org_a.id}/docs/{uuid4()}.pdf",
    )
    db_session.add(duplicate_in_a)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_membership_roles_jobs_events_and_restrict_delete(db_session: Session) -> None:
    user_id = uuid4()
    org = Organization(name="Gamma Metals")
    db_session.add(org)
    db_session.flush()

    membership = OrganizationMembership(
        organization_id=org.id,
        user_id=user_id,
        role="owner",
    )
    install = Installation(organization_id=org.id, name="Furnace 1", country_code="IN")
    db_session.add_all([membership, install])
    db_session.flush()

    doc = Document(
        organization_id=org.id,
        installation_id=install.id,
        uploaded_by_user_id=user_id,
        document_type="fuel_invoice",
        original_filename="fuel.pdf",
        content_type="application/pdf",
        byte_size=2048,
        source_sha256="c" * 64,
        storage_key=f"orgs/{org.id}/docs/{uuid4()}.pdf",
    )
    db_session.add(doc)
    db_session.flush()

    job = ProcessingJob(
        organization_id=org.id,
        document_id=doc.id,
        job_type="extract_and_validate",
        status="queued",
        idempotency_key="init-1",
        created_by_user_id=user_id,
    )
    db_session.add(job)
    db_session.flush()

    event = JobEvent(
        organization_id=org.id,
        job_id=job.id,
        from_status=None,
        to_status="queued",
        actor_type="user",
        actor_id=str(user_id),
        reason_code="process_requested",
    )
    audit = AuditEvent(
        organization_id=org.id,
        actor_type="user",
        actor_id=str(user_id),
        action="document.uploaded",
        target_type="document",
        target_id=doc.id,
        request_id="req_test1234",
    )
    db_session.add_all([event, audit])
    db_session.flush()

    db_session.delete(org)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
