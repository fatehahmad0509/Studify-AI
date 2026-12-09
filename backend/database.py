from datetime import timedelta

from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from .config import get_settings
from .timeutil import today

settings = get_settings()

_is_postgres = settings.database_url.startswith("postgresql")

# NullPool, NeonDB'nin harici pooler'ı ile kullanılırken önerilir.
engine = create_async_engine(
    settings.database_url,
    poolclass=NullPool,
    echo=False,
    connect_args={"ssl": "require"} if (_is_postgres and settings.database_ssl) else {},
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Eski sürümlerde users tablosuna sonradan eklenen sütunlar (idempotent).
_USER_COLUMNS = {
    "xp_points": "INTEGER DEFAULT 0",
    "level": "INTEGER DEFAULT 1",
    "streak_count": "INTEGER DEFAULT 0",
    "last_action_date": "DATE",
    "token_version": "INTEGER NOT NULL DEFAULT 0",
}


async def init_db():
    from .models import Quota  # noqa: F401  (modeller Base.metadata'ya kayıtlı olmalı)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if _is_postgres:
            # Gerçek hatalar artık yutulmuyor; IF NOT EXISTS zaten tekrar çalıştırmayı güvenli yapar.
            for column, ddl in _USER_COLUMNS.items():
                await conn.execute(text(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {ddl}"))
    await cleanup_old_quotas()


async def cleanup_old_quotas() -> None:
    """Eski kota satırlarını siler (açılışta ve arka planda periyodik olarak çalışır)."""
    from .models import Quota

    async with engine.begin() as conn:
        await conn.execute(delete(Quota).where(Quota.date < today() - timedelta(days=2)))
