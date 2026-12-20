"""API tests for health probes, unified error envelope, and legacy route removal."""

from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app


def test_healthz_returns_ok_without_db_details(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "environment": "test"}
    assert "X-Request-ID" in response.headers


def test_readyz_succeeds_with_live_postgres(client: TestClient) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_readyz_returns_unified_error_envelope_when_db_down(
    test_settings: Settings,
) -> None:
    class _BrokenSession:
        def execute(self, *_args: object, **_kwargs: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

        def rollback(self) -> None:
            pass

        def close(self) -> None:
            pass

    app = create_app(test_settings)

    def _broken_db() -> Iterator[Session]:
        yield _BrokenSession()  # type: ignore[misc]

    app.dependency_overrides[get_db] = _broken_db
    with TestClient(app) as test_client:
        response = test_client.get("/readyz")

    assert response.status_code == 503
    body = response.json()
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert body["error"]["request_id"].startswith("req_")
    assert "password" not in body["error"]["message"].lower()


def test_unknown_route_uses_unified_error_envelope_and_preserves_safe_request_id(
    client: TestClient,
) -> None:
    response = client.get(
        "/api/v1/does-not-exist",
        headers={"X-Request-ID": "trace-abc-12345"},
    )
    assert response.status_code == 404
    body = response.json()
    assert body == {
        "error": {
            "code": "RESOURCE_NOT_FOUND",
            "message": "Not Found",
            "request_id": "trace-abc-12345",
            "details": None,
        }
    }
    assert response.headers["X-Request-ID"] == "trace-abc-12345"


def test_legacy_unauthenticated_prototype_routes_are_removed(
    client: TestClient,
) -> None:
    assert client.post("/validate", json={}).status_code == 404
    assert client.post("/demo/workflow", json={}).status_code == 404
    assert client.post("/documents/preview").status_code == 404
