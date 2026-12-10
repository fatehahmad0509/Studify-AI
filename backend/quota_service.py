from contextlib import asynccontextmanager

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from .models import Quota, User
from .timeutil import today

LIMITS = {
    "FREE": {
        "flashcard_count": 5,
        "image_upload_count": 3,
        "ai_coach_count": 10,
        "quiz_count": 1,
        "summary_count": 3,
    },
    "PLUS": {
        "flashcard_count": 25,
        "image_upload_count": 15,
        "ai_coach_count": 50,
        "quiz_count": 10,
        "summary_count": 15,
    },
}

QUOTA_TYPES = frozenset(LIMITS["FREE"])


def get_limits(plan_type: str) -> dict:
    return LIMITS.get(plan_type, LIMITS["FREE"])


async def get_or_create_quota(user_id: int, db: AsyncSession) -> Quota:
    """Returns today's quota row; safe against concurrent-creation races."""
    day = today()
    query = select(Quota).where(Quota.user_id == user_id, Quota.date == day)
    quota = (await db.execute(query)).scalars().first()
    if quota:
        return quota

    try:
        async with db.begin_nested():
            db.add(Quota(user_id=user_id, date=day))
    except IntegrityError:
        pass  # Another request created it at the same time
    await db.commit()
    return (await db.execute(query)).scalars().first()


def quota_exceeded(quota_type: str, plan_type: str) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail={
            "error": "quota_exceeded",
            "quota_type": quota_type,
            "limit": get_limits(plan_type)[quota_type],
            "plan_type": plan_type,
        },
    )


async def reserve_quota(user_id: int, quota_type: str, plan_type: str, db: AsyncSession) -> bool:
    """Reserves quota with a single atomic UPDATE (check and increment are not separate steps)."""
    if quota_type not in QUOTA_TYPES:
        raise ValueError(f"Unknown quota type: {quota_type}")
    await get_or_create_quota(user_id, db)
    column = getattr(Quota, quota_type)
    limit = get_limits(plan_type)[quota_type]
    result = await db.execute(
        update(Quota)
        .where(Quota.user_id == user_id, Quota.date == today(), column < limit)
        .values({quota_type: column + 1})
    )
    await db.commit()
    return result.rowcount == 1


async def release_quota(user_id: int, quota_type: str, db: AsyncSession) -> None:
    """Refunds the reserved quota when an operation fails."""
    column = getattr(Quota, quota_type)
    await db.execute(
        update(Quota)
        .where(Quota.user_id == user_id, Quota.date == today(), column > 0)
        .values({quota_type: column - 1})
    )
    await db.commit()


@asynccontextmanager
async def reserved_quota(user: User, quota_type: str, db: AsyncSession):
    """Reserves quota; refunds it if the block raises, returns 429 if the limit is reached."""
    if not await reserve_quota(user.id, quota_type, user.plan_type, db):
        raise quota_exceeded(quota_type, user.plan_type)
    try:
        yield
    except BaseException:
        await db.rollback()
        await release_quota(user.id, quota_type, db)
        raise


async def get_quota_info(user_id: int, plan_type: str, db: AsyncSession) -> dict:
    quota = await get_or_create_quota(user_id, db)
    limits = get_limits(plan_type)
    info = {}
    for quota_type in QUOTA_TYPES:
        info[quota_type] = getattr(quota, quota_type) or 0
        info[quota_type.replace("_count", "_limit")] = limits[quota_type]
    return info
