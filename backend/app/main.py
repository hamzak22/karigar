"""Karigar API application factory."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__, sweeper
from app.core.config import Settings, get_settings
from app.core.db import Database
from app.core.errors import register_exception_handlers
from app.core.logging import add_https_redirect, add_request_logging, configure_logging
from app.core.throttle import LoginThrottle
from app.routers import (
    auth,
    bids,
    bookings,
    catalog,
    health,
    jobs,
    notifications,
    saved_jobs,
    support,
    workers,
)
from app.schemas.common import ErrorBody

API_PREFIX = "/api"

_ERROR_RESPONSES: dict = {
    401: {"model": ErrorBody, "description": "Missing, invalid or expired token"},
    403: {"model": ErrorBody, "description": "Worker mode is off, or not your record"},
    422: {"model": ErrorBody, "description": "Invalid input"},
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging()
    db = Database(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await db.open()
        sweep = asyncio.create_task(sweeper.run(db))
        try:
            yield
        finally:
            sweep.cancel()
            with suppress(asyncio.CancelledError):
                await sweep
            await db.close()

    app = FastAPI(
        title="Karigar API",
        version=__version__,
        description="On-demand service marketplace. All endpoints are under /api.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.db = db
    app.state.login_throttle = LoginThrottle()  # REQ-AUTH-12: 5 failures / 10 min -> 60 s

    # Middleware: the last one added runs first.
    add_request_logging(app)
    if settings.is_prod:
        add_https_redirect(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,  # bearer tokens, no cookies
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After"],  # lets the client show the login cool-down
    )

    register_exception_handlers(app)

    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(catalog.router, prefix=API_PREFIX)  # cities are public; see the router
    app.include_router(workers.router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    app.include_router(jobs.router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    app.include_router(bids.router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    app.include_router(bookings.router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    app.include_router(notifications.router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    app.include_router(saved_jobs.router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    app.include_router(support.router, prefix=API_PREFIX, responses=_ERROR_RESPONSES)
    return app


app = create_app()
