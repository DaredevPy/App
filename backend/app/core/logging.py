import logging
import sys
import time
import uuid
from contextvars import ContextVar
from typing import Awaitable, Callable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

CORRELATION_ID_HEADER = "X-Correlation-ID"
_correlation_id: ContextVar[str] = ContextVar("correlation_id", default="-")
logger = logging.getLogger(__name__)


def get_correlation_id() -> str:
    return _correlation_id.get()


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        supplied = (request.headers.get(CORRELATION_ID_HEADER) or "").strip()
        correlation_id = (
            supplied[:128]
            if supplied and all(char.isalnum() or char in "-_" for char in supplied)
            else str(uuid.uuid4())
        )
        token = _correlation_id.set(correlation_id)
        status_code = 500
        started_at = time.perf_counter()
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers[CORRELATION_ID_HEADER] = correlation_id
            return response
        finally:
            duration_ms = int((time.perf_counter() - started_at) * 1000)
            logger.info(
                "request_completed method=%s path=%s status=%s duration_ms=%s correlation_id=%s",
                request.method,
                request.url.path,
                status_code,
                duration_ms,
                correlation_id,
            )
            _correlation_id.reset(token)


def configure_logging(debug: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stdout,
        force=True,
    )
