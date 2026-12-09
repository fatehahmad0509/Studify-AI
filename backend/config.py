from functools import lru_cache
from urllib.parse import urlparse, urlunparse

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://user:password@localhost/studify"
    # Zorunlu: varsayılan yok. Uygulama zayıf/eksik anahtarla başlamaz.
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    gemini_api_key: str = "DUMMY_KEY"
    # Yerel (SSL'siz) PostgreSQL için DATABASE_SSL=false yapılabilir.
    database_ssl: bool = True
    # Frontend başka bir origin'den servis edilirse: CORS_ORIGINS=["https://ornek.com"]
    cors_origins: list[str] = []
    # Uygulama kaç reverse proxy'nin arkasında? 0 = proxy yok (doğrudan bağlantı IP'si kullanılır).
    # Render gibi tek proxy'li ortamlarda TRUSTED_PROXY_HOPS=1 yapın; X-Forwarded-For sondan okunur.
    trusted_proxy_hops: int = 0
    # Aynı IP'den saatte en fazla kaç kayıt denemesi yapılabilir.
    register_max_per_hour: int = 5

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        if len(v) < MIN_SECRET_LENGTH or v.lower() in {"supersecret", "your_super_secret_key", "changeme"}:
            raise ValueError(
                f"SECRET_KEY en az {MIN_SECRET_LENGTH} karakter olmalı ve tahmin edilebilir olmamalı. "
                "Üretmek için: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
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

            # asyncpg SSL ayarını URL'den değil connect_args'tan bekler
            # (?sslmode=require&channel_binding=... gibi parametreleri temizle).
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
