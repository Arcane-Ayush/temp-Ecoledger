"""JWT bearer authentication and Principal extraction (Option B)."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import jwt
from jwt import InvalidTokenError as PyJWTInvalidTokenError
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.errors import AppError


@dataclass(frozen=True, slots=True)
class Principal:
    """Verified caller identity derived exclusively from a validated JWT."""

    user_id: UUID
    email: str | None = None


class JWTVerifier:
    """Verifies Supabase Auth / OIDC JWTs against a JWKS endpoint."""

    def __init__(self, settings: Settings) -> None:
        self._issuer = settings.auth_jwt_issuer.strip()
        self._audience = settings.auth_jwt_audience.strip()
        self._algorithms = list(settings.auth_jwt_algorithms)
        self._jwks_url = settings.auth_jwks_url.strip()
        self._jwk_client: PyJWKClient | None = (
            PyJWKClient(self._jwks_url, cache_keys=True) if self._jwks_url else None
        )

    def verify_token(self, token: str) -> Principal:
        """Validate signature, issuer, audience, expiry, and extract user UUID."""
        if not self._jwk_client or not self._issuer or not self._audience:
            raise AppError(
                status_code=401,
                code="AUTH_NOT_CONFIGURED",
                message="Authentication provider is not configured.",
            )

        try:
            signing_key = self._jwk_client.get_signing_key_from_jwt(token)
            claims: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=self._algorithms,
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["sub", "exp", "iss", "aud"]},
            )
            user_id = UUID(str(claims["sub"]))
        except (PyJWTInvalidTokenError, ValueError, KeyError) as exc:
            raise AppError(
                status_code=401,
                code="INVALID_TOKEN",
                message="Invalid or expired authentication token.",
            ) from exc

        raw_email = claims.get("email")
        email = str(raw_email) if isinstance(raw_email, str) and raw_email else None
        return Principal(user_id=user_id, email=email)
