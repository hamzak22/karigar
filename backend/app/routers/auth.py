"""F1 endpoints: POST /api/auth/register, POST /api/auth/login, GET and PATCH /api/auth/me.

Logout (REQ-AUTH-11) is client-side: the stateless API keeps no session to end.
"""

from fastapi import APIRouter, Depends, Request, status

from app.core.db import Database
from app.core.deps import current_user, get_db, get_login_throttle
from app.core.security import TokenClaims
from app.core.throttle import LoginThrottle
from app.schemas.auth import AccountUpdateIn, AuthOut, LoginIn, RegisterIn, UserOut
from app.schemas.common import ErrorBody
from app.services import auth as service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": ErrorBody, "description": "E-mail already registered (EMAIL_TAKEN)"},
        422: {"model": ErrorBody, "description": "Invalid field, or unknown city"},
    },
)
async def register(data: RegisterIn, request: Request, db: Database = Depends(get_db)) -> AuthOut:
    """Create an account and sign the user in (REQ-AUTH-1 to 5).

    `role` is the side the user starts on. WORKER also turns on worker mode; any account can
    post jobs, and a CUSTOMER can turn on worker mode later with POST /api/workers/me.
    """
    return await service.register(db, request.app.state.settings, data)


@router.post(
    "/login",
    response_model=AuthOut,
    responses={
        401: {"model": ErrorBody, "description": "Wrong e-mail or password (one generic message)"},
        429: {"model": ErrorBody, "description": "Too many failed attempts; see Retry-After"},
    },
)
async def login(
    data: LoginIn,
    request: Request,
    db: Database = Depends(get_db),
    throttle: LoginThrottle = Depends(get_login_throttle),
) -> AuthOut:
    """Exchange e-mail and password for a 24-hour bearer token (REQ-AUTH-6, 7, 12)."""
    return await service.login(db, request.app.state.settings, throttle, data)


@router.get(
    "/me",
    response_model=UserOut,
    responses={401: {"model": ErrorBody, "description": "Missing, invalid or expired token"}},
)
async def me(user: TokenClaims = Depends(current_user), db: Database = Depends(get_db)) -> UserOut:
    """The signed-in user's account, so the client can restore a session on reload."""
    return await service.current_user_profile(db, user.user_id)


@router.patch(
    "/me",
    response_model=UserOut,
    responses={
        401: {"model": ErrorBody, "description": "Missing, invalid or expired token"},
        409: {"model": ErrorBody, "description": "Worker with an active booking (ACTIVE_BOOKINGS)"},
        422: {"model": ErrorBody, "description": "Unknown city (UNKNOWN_CITY)"},
    },
)
async def update_me(
    data: AccountUpdateIn,
    user: TokenClaims = Depends(current_user),
    db: Database = Depends(get_db),
) -> UserOut:
    """Change your home city. Workers: your job feed moves with you, and pending offers and
    direct requests in the old city are withdrawn. Not possible during an active booking."""
    return await service.update_account(db, user.user_id, data)
