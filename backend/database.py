from datetime import timedelta

from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from .config import get_settings
from .timeutil import today

settings = get_settings()

_is_postgres = settings.database_url.startswith("postgresql")

# NullPool is recommended when using NeonDB's external pooler.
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


# Columns added to the users table after earlier versions (idempotent).
_USER_COLUMNS = {
    "xp_points": "INTEGER DEFAULT 0",
    "level": "INTEGER DEFAULT 1",
    "streak_count": "INTEGER DEFAULT 0",
    "last_action_date": "DATE",
    "token_version": "INTEGER NOT NULL DEFAULT 0",
}


async def init_db():
    from .models import Quota  # noqa: F401  (models must be registered on Base.metadata)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if _is_postgres:
            # Real errors are no longer swallowed; IF NOT EXISTS already makes re-running safe.
            for column, ddl in _USER_COLUMNS.items():
                await conn.execute(text(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {ddl}"))
    await cleanup_old_quotas()


async def cleanup_old_quotas() -> None:
    """Deletes old quota rows (runs at startup and periodically in the background)."""
    from .models import Quota

    async with engine.begin() as conn:
        await conn.execute(delete(Quota).where(Quota.date < today() - timedelta(days=2)))
