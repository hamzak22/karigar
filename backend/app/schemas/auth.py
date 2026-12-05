"""F1 request/response models. Field rules: REQ-AUTH-1, 3, 4."""

import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

# The side a user starts on (BR-1 revised). It only picks the first home screen: every account
# can post jobs, and worker mode can be turned on later with POST /api/workers/me.
Role = Literal["CUSTOMER", "WORKER"]

_PHONE_LOCAL = re.compile(r"^03\d{9}$")  # 03XXXXXXXXX
_PHONE_INTL = re.compile(r"^\+923\d{9}$")  # +923XXXXXXXXX


def normalise_phone(value: str) -> str:
    """Accept only the two SRS formats (REQ-AUTH-3) and store one: +923XXXXXXXXX."""
    v = value.strip()
    if _PHONE_INTL.fullmatch(v):
        return v
    if _PHONE_LOCAL.fullmatch(v):
        return "+92" + v[1:]
    raise ValueError("Enter a Pakistani mobile number like 03001234567 or +923001234567")


def check_password(value: str) -> str:
    """At least 8 characters with at least one letter and one digit (REQ-AUTH-4)."""
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters")
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("Password must contain at least one letter and one number")
    return value


def normalise_email(value: str) -> str:
    return value.strip().lower()


Phone = Annotated[str, AfterValidator(normalise_phone)]
# Upper bound stops very long inputs from making Argon2 slow on purpose.
Password = Annotated[str, Field(max_length=128), AfterValidator(check_password)]
Email = Annotated[EmailStr, Field(max_length=120), AfterValidator(normalise_email)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


class RegisterIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "full_name": "Ali Raza",
                "email": "ali@example.com",
                "phone": "03001234567",
                "password": "karigar123",
                "city_id": 1,
                "role": "WORKER",
            }
        }
    )

    full_name: FullName
    email: Email
    phone: Phone
    password: Password
    city_id: int = Field(gt=0)
    role: Role


class LoginIn(BaseModel):
    # No format rules here: a login must never reveal which part was wrong (REQ-AUTH-7).
    email: Annotated[str, Field(min_length=1, max_length=254)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class AccountUpdateIn(BaseModel):
    """Change account settings. Today only the home city, for customers and workers alike."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"city_id": 3}})

    city_id: int = Field(gt=0)


class CityOut(BaseModel):
    city_id: int
    name: str


class UserOut(BaseModel):
    """The signed-in user's own account. Never contains the password hash (REQ-AUTH-4)."""

    user_id: int
    full_name: str
    email: str
    phone: str
    registered_as: Role  # the side chosen at sign-up; the client's default toggle position
    is_worker: bool  # worker mode is on: the Worker side of the toggle is available
    city: CityOut
    created_at: datetime


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_at: datetime
    user: UserOut
