"""Repository for append-only tenant audit events."""

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.evidence.models import AuditEvent
from app.modules.jobs.models import ActorType


def record_audit_event(
    db: Session,
    *,
    organization_id: UUID,
    actor_type: ActorType,
    actor_id: str,
    action: str,
    target_type: str,
    target_id: UUID | None = None,
    request_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    """Append an immutable audit event within the caller's active transaction."""
    event = AuditEvent(
        organization_id=organization_id,
        actor_type=actor_type.value,
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        request_id=request_id,
        details=details or {},
    )
    db.add(event)
    db.flush()
    return event
