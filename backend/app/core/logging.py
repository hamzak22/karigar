"""Request logging and HTTPS enforcement middleware.

Logs method, path, status, duration and user id only: never headers, tokens or bodies
(NFR-SEC-8). Adds a `Server-Timing` header so NFR-PERF-1 can be checked from the client.
"""

import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse

log = logging.getLogger("karigar.request")


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def add_request_logging(app: FastAPI) -> None:
    @app.middleware("http")
    async def _log_requests(request: Request, call_next):  # type: ignore[no-untyped-def]
        start = time.perf_counter()
        response = await call_next(request)
        ms = (time.perf_counter() - start) * 1000
        response.headers["Server-Timing"] = f"app;dur={ms:.1f}"
        log.info(
            "%s %s %s %.1fms user=%s",
            request.method,
            request.url.path,
            response.status_code,
            ms,
            getattr(request.state, "user_id", "-"),
        )
        return response


def add_https_redirect(app: FastAPI) -> None:
    """REQ-COM-1: behind Render's proxy, refuse plain HTTP by redirecting to HTTPS."""

    @app.middleware("http")
    async def _force_https(request: Request, call_next):  # type: ignore[no-untyped-def]
        if request.headers.get("x-forwarded-proto", "https") == "http":
            return RedirectResponse(request.url.replace(scheme="https"), status_code=308)
        return await call_next(request)
