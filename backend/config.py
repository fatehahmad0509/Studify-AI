import os
from functools import lru_cache
from urllib.parse import urlparse, urlunparse

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://user:password@localhost/studify"
    # Required: no default. The app will not start with a weak or missing key.
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    gemini_api_key: str = "DUMMY_KEY"
    # Set DATABASE_SSL=false for local PostgreSQL without SSL.
    database_ssl: bool = True
    # If the frontend is served from a different origin: CORS_ORIGINS=["https://example.com"]
    cors_origins: list[str] = []
    # How many reverse proxies is the app behind? 0 = no proxy (the direct connection IP is used).
    # If unset: 1 on Render (when the RENDER environment variable exists), otherwise 0. X-Forwarded-For is read from the end.
    trusted_proxy_hops: int | None = None
    # Maximum number of registration attempts per hour from the same IP.
    register_max_per_hour: int = 5

    @model_validator(mode="after")
    def default_proxy_hops(self) -> "Settings":
        # Render forwards every request through its own proxy; if this stays 0, all users are counted as a single IP.
        if self.trusted_proxy_hops is None:
            self.trusted_proxy_hops = 1 if os.environ.get("RENDER") else 0
        return self

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        if len(v) < MIN_SECRET_LENGTH or v.lower() in {"supersecret", "your_super_secret_key", "changeme"}:
            raise ValueError(
                f"SECRET_KEY must be at least {MIN_SECRET_LENGTH} characters long and must not be guessable. "
                "To generate one: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        return v

    @field_validator("database_url", mode="before")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                v = v.replace("postgres://", "postgresql+asyncpg://", 1)
            elif v.startswith("postgresql://"):
                v = v.replace("postgresql://", "postgresql+asyncpg://", 1)

            # asyncpg expects the SSL setting in connect_args, not in the URL
            # (strip parameters such as ?sslmode=require&channel_binding=...).
            if "?" in v:
                v = urlunparse(urlparse(v)._replace(query=""))
        return v

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
