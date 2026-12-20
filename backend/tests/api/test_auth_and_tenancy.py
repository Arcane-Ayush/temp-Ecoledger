"""Two-tenant authentication, RBAC, and URL-tampering (IDOR) security tests."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.dependencies import get_jwt_verifier
from app.core.errors import AppError
from app.core.security import JWTVerifier, Principal
from app.db.session import get_db
from app.main import create_app
from app.modules.evidence.models import AuditEvent
from app.modules.organizations.models import OrganizationMembership, OrganizationRole

TEST_ISSUER = "https://example.supabase.co/auth/v1"
TEST_AUDIENCE = "authenticated"


class _TestRSAJWTVerifier(JWTVerifier):
    """Test-only verifier running real PyJWT RS256/iss/aud/exp checks against a local RSA key."""

    def __init__(self, settings: Settings, public_key: rsa.RSAPublicKey) -> None:
        super().__init__(settings)
        self._public_key = public_key

    def verify_token(self, token: str) -> Principal:
        try:
            claims: dict[str, Any] = jwt.decode(
                token,
                self._public_key,
                algorithms=["RS256"],
                audience=self._issuer and self._audience,
                issuer=self._issuer,
                options={"require": ["sub", "exp", "iss", "aud"]},
            )
            user_id = UUID(str(claims["sub"]))
        except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
            raise AppError(
                status_code=401,
                code="INVALID_TOKEN",
                message="Invalid or expired authentication token.",
            ) from exc

        raw_email = claims.get("email")
        email = str(raw_email) if isinstance(raw_email, str) and raw_email else None
        return Principal(user_id=user_id, email=email)


@pytest.fixture(scope="module")
def rsa_keys() -> tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def _make_token(
    private_key: rsa.RSAPrivateKey,
    *,
    sub: str,
    email: str | None = None,
    issuer: str = TEST_ISSUER,
    audience: str = TEST_AUDIENCE,
    expires_delta: timedelta = timedelta(minutes=15),
) -> str:
    now = datetime.now(tz=UTC)
    payload: dict[str, Any] = {
        "sub": sub,
        "iss": issuer,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    if email is not None:
        payload["email"] = email
    return jwt.encode(payload, private_key, algorithm="RS256")


@pytest.fixture()
def auth_client(
    test_settings: Settings,
    db_session: Session,
    rsa_keys: tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> Iterator[TestClient]:
    _, public_key = rsa_keys
    settings = test_settings.model_copy(
        update={
            "auth_jwt_issuer": TEST_ISSUER,
            "auth_jwt_audience": TEST_AUDIENCE,
            "auth_jwks_url": "https://example.supabase.co/auth/v1/.well-known/jwks.json",
        }
    )
    verifier = _TestRSAJWTVerifier(settings, public_key)
    app = create_app(settings)

    def _override_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_jwt_verifier] = lambda: verifier

    with TestClient(app) as test_client:
        yield test_client


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_and_invalid_tokens_are_rejected(
    auth_client: TestClient,
    rsa_keys: tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    private_key, _ = rsa_keys
    user_id = str(uuid4())

    # 1. Missing token
    r_missing = auth_client.get("/api/v1/me")
    assert r_missing.status_code == 401
    assert r_missing.json()["error"]["code"] == "AUTH_REQUIRED"

    # 2. Malformed token
    r_bad = auth_client.get("/api/v1/me", headers=_auth_header("not-a-jwt"))
    assert r_bad.status_code == 401
    assert r_bad.json()["error"]["code"] == "INVALID_TOKEN"

    # 3. Expired token
    expired = _make_token(
        private_key, sub=user_id, expires_delta=timedelta(minutes=-5)
    )
    assert auth_client.get("/api/v1/me", headers=_auth_header(expired)).status_code == 401

    # 4. Wrong issuer
    wrong_iss = _make_token(private_key, sub=user_id, issuer="https://evil.example.com")
    assert auth_client.get("/api/v1/me", headers=_auth_header(wrong_iss)).status_code == 401

    # 5. Wrong audience
    wrong_aud = _make_token(private_key, sub=user_id, audience="anon")
    assert auth_client.get("/api/v1/me", headers=_auth_header(wrong_aud)).status_code == 401

    # 6. Wrong signing key
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    wrong_sig = _make_token(other_key, sub=user_id)
    assert auth_client.get("/api/v1/me", headers=_auth_header(wrong_sig)).status_code == 401


def test_two_tenant_isolation_and_url_tampering_denied(
    auth_client: TestClient,
    db_session: Session,
    rsa_keys: tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    private_key, _ = rsa_keys
    user_a_id = uuid4()
    user_b_id = uuid4()

    token_a = _make_token(private_key, sub=str(user_a_id), email="alice@org-a.test")
    token_b = _make_token(private_key, sub=str(user_b_id), email="bob@org-b.test")

    # User A creates Org A and Installation A
    org_a_res = auth_client.post(
        "/api/v1/organizations",
        json={"name": "Alpha Steel Works"},
        headers=_auth_header(token_a),
    )
    assert org_a_res.status_code == 201
    org_a = org_a_res.json()
    assert org_a["role"] == "owner"

    inst_a_res = auth_client.post(
        f"/api/v1/organizations/{org_a['id']}/installations",
        json={"name": "Pune Rolling Unit 1", "sector": "iron_and_steel", "country_code": "IN"},
        headers=_auth_header(token_a),
    )
    assert inst_a_res.status_code == 201
    inst_a = inst_a_res.json()

    # User B creates Org B and Installation B
    org_b_res = auth_client.post(
        "/api/v1/organizations",
        json={"name": "Beta Alloys"},
        headers=_auth_header(token_b),
    )
    assert org_b_res.status_code == 201
    org_b = org_b_res.json()

    inst_b_res = auth_client.post(
        f"/api/v1/organizations/{org_b['id']}/installations",
        json={"name": "Surat Foundry", "sector": "aluminium", "country_code": "IN"},
        headers=_auth_header(token_b),
    )
    assert inst_b_res.status_code == 201
    inst_b = inst_b_res.json()

    # /me and /organizations only expose caller's own organizations
    me_a = auth_client.get("/api/v1/me", headers=_auth_header(token_a))
    assert me_a.status_code == 200
    assert me_a.json()["user_id"] == str(user_a_id)
    assert [m["organization_id"] for m in me_a.json()["memberships"]] == [org_a["id"]]

    orgs_a = auth_client.get("/api/v1/organizations", headers=_auth_header(token_a))
    assert orgs_a.status_code == 200
    assert [o["id"] for o in orgs_a.json()["items"]] == [org_a["id"]]

    # User A can read their own installation
    own_inst = auth_client.get(
        f"/api/v1/organizations/{org_a['id']}/installations/{inst_a['id']}",
        headers=_auth_header(token_a),
    )
    assert own_inst.status_code == 200
    assert own_inst.json()["name"] == "Pune Rolling Unit 1"

    # URL Tampering 1: User A swaps org_id to Org B -> 404 (anti-enumeration)
    assert (
        auth_client.get(
            f"/api/v1/organizations/{org_b['id']}/installations",
            headers=_auth_header(token_a),
        ).status_code
        == 404
    )
    assert (
        auth_client.get(
            f"/api/v1/organizations/{org_b['id']}/installations/{inst_b['id']}",
            headers=_auth_header(token_a),
        ).status_code
        == 404
    )
    assert (
        auth_client.post(
            f"/api/v1/organizations/{org_b['id']}/installations",
            json={"name": "Injected Plant"},
            headers=_auth_header(token_a),
        ).status_code
        == 404
    )

    # URL Tampering 2: User A uses their own org_id but swaps installation_id to Org B's -> 404
    assert (
        auth_client.get(
            f"/api/v1/organizations/{org_a['id']}/installations/{inst_b['id']}",
            headers=_auth_header(token_a),
        ).status_code
        == 404
    )

    # Audit events recorded for Org A
    audit_actions = list(
        db_session.execute(
            select(AuditEvent.action).where(AuditEvent.organization_id == UUID(org_a["id"]))
        ).scalars()
    )
    assert "organization.created" in audit_actions
    assert "installation.created" in audit_actions


def test_rbac_member_cannot_create_installation_and_duplicate_name_returns_409(
    auth_client: TestClient,
    db_session: Session,
    rsa_keys: tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    private_key, _ = rsa_keys
    owner_id = uuid4()
    member_id = uuid4()

    owner_token = _make_token(private_key, sub=str(owner_id))
    member_token = _make_token(private_key, sub=str(member_id))

    org_res = auth_client.post(
        "/api/v1/organizations",
        json={"name": "Delta Forgings"},
        headers=_auth_header(owner_token),
    )
    assert org_res.status_code == 201
    org_id = org_res.json()["id"]

    # Add member_id with 'member' role
    db_session.add(
        OrganizationMembership(
            organization_id=UUID(org_id),
            user_id=member_id,
            role=OrganizationRole.MEMBER.value,
        )
    )
    db_session.flush()

    # Member can list installations (200)
    assert (
        auth_client.get(
            f"/api/v1/organizations/{org_id}/installations",
            headers=_auth_header(member_token),
        ).status_code
        == 200
    )

    # Member cannot create installation (403)
    denied = auth_client.post(
        f"/api/v1/organizations/{org_id}/installations",
        json={"name": "Unauthorized Plant"},
        headers=_auth_header(member_token),
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "INSUFFICIENT_ROLE"

    # Owner creates two installations -> second with same name returns 409
    first = auth_client.post(
        f"/api/v1/organizations/{org_id}/installations",
        json={"name": "Plant One", "country_code": "IN"},
        headers=_auth_header(owner_token),
    )
    assert first.status_code == 201

    dup = auth_client.post(
        f"/api/v1/organizations/{org_id}/installations",
        json={"name": "Plant One", "country_code": "IN"},
        headers=_auth_header(owner_token),
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "INSTALLATION_NAME_CONFLICT"

    # Bounded pagination rejects limit > 100
    bad_page = auth_client.get(
        f"/api/v1/organizations/{org_id}/installations?limit=101",
        headers=_auth_header(owner_token),
    )
    assert bad_page.status_code == 422
    assert bad_page.json()["error"]["code"] == "VALIDATION_ERROR"
