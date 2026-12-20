"""Request middleware for correlation IDs."""

import re
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import request_id_ctx

_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_.\-]{8,64}$")


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach a safe request_id to every request/response and logging context."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        raw_header = request.headers.get("X-Request-ID", "").strip()
        request_id = (
            raw_header if _SAFE_REQUEST_ID_RE.match(raw_header) else f"req_{uuid4().hex}"
        )
        request.state.request_id = request_id
        token = request_id_ctx.set(request_id)
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response
