"""FastAPI dependencies for authentication and tenant-scoped RBAC."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Path, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import JWTVerifier, Principal
from app.db.session import get_db
from app.modules.organizations.models import OrganizationMembership, OrganizationRole

_bearer_scheme = HTTPBearer(auto_error=False)


def get_jwt_verifier(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> JWTVerifier:
    """Return a cached JWTVerifier instance stored on app.state."""
    verifier: JWTVerifier | None = getattr(request.app.state, "jwt_verifier", None)
    if verifier is None:
        verifier = JWTVerifier(settings)
        request.app.state.jwt_verifier = verifier
    return verifier


def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    verifier: Annotated[JWTVerifier, Depends(get_jwt_verifier)],
) -> Principal:
    """Authenticate the caller from an HTTP Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppError(
            status_code=401,
            code="AUTH_REQUIRED",
            message="Authentication credentials were not provided.",
        )
    return verifier.verify_token(credentials.credentials)


@dataclass(frozen=True, slots=True)
class OrgContext:
    """Verified tenant membership context for the current request."""

    organization_id: UUID
    principal: Principal
    role: OrganizationRole


def require_org_member(
    org_id: Annotated[UUID, Path(description="Target organization UUID")],
    principal: Annotated[Principal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> OrgContext:
    """Enforce tenant membership; return 404 to non-members to block org UUID enumeration."""
    membership = (
        db.query(OrganizationMembership)
        .filter(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == principal.user_id,
        )
        .one_or_none()
    )
    if membership is None:
        raise AppError(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message="The requested resource was not found or is not accessible.",
        )
    return OrgContext(
        organization_id=org_id,
        principal=principal,
        role=OrganizationRole(membership.role),
    )


def require_org_role(*allowed_roles: OrganizationRole) -> Callable[[OrgContext], OrgContext]:
    """Dependency factory requiring the caller to hold one of the specified org roles."""
    allowed_set = frozenset(allowed_roles)

    def _check_role(
        ctx: Annotated[OrgContext, Depends(require_org_member)],
    ) -> OrgContext:
        if ctx.role not in allowed_set:
            raise AppError(
                status_code=403,
                code="INSUFFICIENT_ROLE",
                message="You do not have permission to perform this action in this organization.",
            )
        return ctx

    return _check_role
