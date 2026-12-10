import os
from functools import lru_cache
from urllib.parse import urlparse, urlunparse

from pydantic import field_validator, model_validator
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
    # Ayarlanmazsa: Render'da (RENDER ortam değişkeni varsa) 1, aksi halde 0. X-Forwarded-For sondan okunur.
    trusted_proxy_hops: int | None = None
    # Aynı IP'den saatte en fazla kaç kayıt denemesi yapılabilir.
    register_max_per_hour: int = 5

    @model_validator(mode="after")
    def default_proxy_hops(self) -> "Settings":
        # Render her isteği kendi proxy'si üzerinden iletir; 0 kalırsa tüm kullanıcılar tek IP sayılır.
        if self.trusted_proxy_hops is None:
            self.trusted_proxy_hops = 1 if os.environ.get("RENDER") else 0
        return self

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
