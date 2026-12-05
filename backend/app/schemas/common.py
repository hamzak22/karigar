from typing import Literal

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    """Every error response has this shape (REQ-COM-5)."""

    code: str = Field(examples=["JOB_NOT_OPEN"])
    message: str = Field(examples=["Job is no longer open."])
    fields: dict[str, str] | None = None


class Page[T](BaseModel):
    """A page of a list endpoint (NFR-PERF-2): fetch size + 1 rows to fill `has_more`."""

    items: list[T]
    page: int
    size: int
    has_more: bool


class PageParams(BaseModel):
    page: int = Field(1, ge=1)
    size: int = Field(10, ge=1, le=20)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
    version: str
