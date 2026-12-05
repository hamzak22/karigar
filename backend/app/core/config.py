"""Typed application settings, loaded from environment variables (and `.env` locally)."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["local", "test", "prod"] = "local"

    # Database (REQ-COM-7): use the Supabase *session pooler* URL with sslmode=require.
    database_url: SecretStr
    db_pool_min: int = 1
    db_pool_max: int = 5
    # Set true only when connecting through Supabase's transaction pooler (port 6543),
    # which does not support server-side prepared statements.
    db_transaction_pooler: bool = False

    # Sessions (REQ-AUTH-6, NFR-SEC-2, TBD-8: 24 h, no refresh token)
    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    jwt_ttl_hours: int = 24

    # Password hashing (NFR-SEC-1, TBD-2: OWASP minimum, raise after benchmarking on Render)
    argon2_time_cost: int = 2
    argon2_memory_kib: int = 19456
    argon2_parallelism: int = 1

    # REQ-COM-3: comma-separated list of allowed browser origins
    cors_origins: str = "http://localhost:5173"

    @field_validator("jwt_secret")
    @classmethod
    def _secret_is_strong(cls, v: SecretStr) -> SecretStr:
        if len(v.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
