"""Structured logging and request correlation context."""

import contextvars
import logging
import re

request_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)

_SENSITIVE_PATTERN = re.compile(
    r"(bearer\s+[a-z0-9\-._~+/]+=*|postgresql(?:\+\w+)?://[^@]+@)",
    re.IGNORECASE,
)


class RequestContextFilter(logging.Filter):
    """Attach request_id and scrub accidental bearer tokens or DSN credentials."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get() or "-"
        if isinstance(record.msg, str):
            record.msg = _SENSITIVE_PATTERN.sub("[REDACTED]", record.msg)
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with request_id formatting once."""
    root = logging.getLogger()
    root.setLevel(level)

    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s level=%(levelname)s logger=%(name)s request_id=%(request_id)s %(message)s"
        )
    )
    handler.addFilter(RequestContextFilter())

    root.handlers.clear()
    root.addHandler(handler)
