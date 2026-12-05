"""FastAPI dependencies: database access, the current user and the worker guard.

REQ-AUTH-8: every protected endpoint verifies the bearer token (401 otherwise).
REQ-AUTH-9 (BR-1 revised): every account can act as a customer, so customer endpoints only
need `current_user`. Worker endpoints use `require_worker`, which returns 403 unless the
account has turned on worker mode (has a worker profile). The client's Customer/Worker
toggle only picks which screens to show; the server never tracks the active side.
"""

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.db import Database
from app.core.errors import Forbidden, Unauthenticated
from app.core.security import InvalidToken, TokenClaims, decode_access_token
from app.core.throttle import LoginThrottle

_bearer = HTTPBearer(auto_error=False, description="JWT from POST /api/auth/login")


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_login_throttle(request: Request) -> LoginThrottle:
    return request.app.state.login_throttle


async def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> TokenClaims:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise Unauthenticated()
    try:
        claims = decode_access_token(credentials.credentials, request.app.state.settings)
    except InvalidToken:
        raise Unauthenticated(
            "SESSION_EXPIRED", "Your session has ended. Please log in again."
        ) from None
    request.state.user_id = claims.user_id  # picked up by the request log
    return claims


async def require_worker(user: TokenClaims = Depends(current_user)) -> TokenClaims:
    if not user.is_worker:
        raise Forbidden("NOT_A_WORKER", "Turn on worker mode in your account to use this.")
    return user
