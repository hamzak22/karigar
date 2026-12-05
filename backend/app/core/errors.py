"""Domain errors and their mapping to HTTP responses.

Services raise the domain errors below and never touch HTTP (NFR-MNT-1). The handlers
turn them into the status codes of REQ-COM-4 and the `{code, message}` body of REQ-COM-5.
Nothing internal (stack traces, SQL, secrets) ever reaches the client (NFR-SEC-8).
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import errors as pg_errors
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("karigar.errors")


class AppError(Exception):
    """Base class for expected, user-facing errors."""

    status_code = 400
    default_code = "BAD_REQUEST"
    default_message = "The request could not be processed."

    def __init__(
        self,
        code: str | None = None,
        message: str | None = None,
        *,
        fields: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.code = code or self.default_code
        self.message = message or self.default_message
        self.fields = fields  # field-level messages, shown next to inputs (REQ-UI-5)
        self.headers = headers
        super().__init__(self.message)


class Unauthenticated(AppError):
    status_code = 401
    default_code = "UNAUTHENTICATED"
    default_message = "Please log in to continue."


class Forbidden(AppError):
    status_code = 403
    default_code = "FORBIDDEN"
    default_message = "You are not allowed to do this."


class NotFound(AppError):
    status_code = 404
    default_code = "NOT_FOUND"
    default_message = "We could not find what you were looking for."


class Conflict(AppError):
    status_code = 409
    default_code = "CONFLICT"
    default_message = "This action is no longer possible. Refresh and try again."


class RuleViolation(AppError):
    status_code = 422
    default_code = "RULE_VIOLATION"
    default_message = "Some of the information is not valid."


class TooManyRequests(AppError):
    status_code = 429
    default_code = "TOO_MANY_REQUESTS"
    default_message = "Too many attempts. Please wait a minute and try again."


def error_body(code: str, message: str, **extra: object) -> dict:
    return {"code": code, "message": message, **extra}


async def _app_error(_: Request, exc: AppError) -> JSONResponse:
    headers = dict(exc.headers or {})
    if isinstance(exc, Unauthenticated):
        headers["WWW-Authenticate"] = "Bearer"
    extra = {"fields": exc.fields} if exc.fields else {}
    return JSONResponse(
        error_body(exc.code, exc.message, **extra), exc.status_code, headers=headers or None
    )


def _clean_msg(msg: str) -> str:
    # Plain language for users (REQ-UI-9). Pydantic prefixes custom validator messages with
    # "Value error, "; the e-mail validator explains its reason in technical terms.
    if msg.startswith("value is not a valid email address"):
        return "Enter a valid e-mail address, like name@example.com"
    return msg.removeprefix("Value error, ").removeprefix("Assertion failed, ")


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Field-level messages so the client can show each error next to its input (REQ-UI-5).
    # Only the message is returned, never the rejected input (it may be a password).
    fields: dict[str, str] = {}
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
        fields.setdefault(".".join(loc) or "_", _clean_msg(err.get("msg", "Invalid value")))
    return JSONResponse(
        error_body("VALIDATION_ERROR", "Some fields need attention.", fields=fields), 422
    )


async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    messages = {404: "This address does not exist.", 405: "This action is not supported here."}
    code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
    message = messages.get(exc.status_code, "The request could not be processed.")
    return JSONResponse(error_body(code, message), exc.status_code, headers=exc.headers)


# BR-1 revised: one account can be on both sides, so it must never deal with itself. Services
# check this first with a clearer message; these database constraints are the last line, and
# if one fires the user still gets a 422 explaining why instead of a 500.
SELF_DEALING: dict[str, tuple[str, str]] = {
    "no_self_bid": ("OWN_JOB", "You cannot bid on a job you posted."),
    "no_self_direct": ("OWN_ACCOUNT", "You cannot send a job request to yourself."),
    "no_self_booking": ("OWN_JOB", "You cannot book yourself."),
    "no_self_review": ("SELF_REVIEW", "You cannot review yourself."),
}


async def _integrity_error(request: Request, exc: pg_errors.IntegrityError) -> JSONResponse:
    rule = SELF_DEALING.get(exc.diag.constraint_name or "")
    if rule is None:  # an unexpected constraint means a bug: treat it as one
        return await _unhandled(request, exc)
    return JSONResponse(error_body(*rule), RuleViolation.status_code)


async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        error_body("INTERNAL_ERROR", "Something went wrong on our side. Please try again."), 500
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, _http_error)  # type: ignore[arg-type]
    app.add_exception_handler(pg_errors.IntegrityError, _integrity_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _unhandled)
