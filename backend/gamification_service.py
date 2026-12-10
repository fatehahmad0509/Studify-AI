from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from .models import User
from .timeutil import today

XP_PER_LEVEL = 100


def effective_streak(user: User) -> int:
    """Read-only streak value: shows 0 if more than one day has been skipped."""
    if not user.last_action_date:
        return 0
    if (today() - user.last_action_date).days > 1:
        return 0
    return user.streak_count or 0


def _touch_streak(user: User) -> None:
    current = today()
    if user.last_action_date is None:
        user.streak_count = 1
    else:
        days_diff = (current - user.last_action_date).days
        if days_diff == 1:
            user.streak_count = (user.streak_count or 0) + 1
        elif days_diff > 1 or not user.streak_count:
            user.streak_count = 1
    user.last_action_date = current


async def add_xp(user_id: int, xp_amount: int, db: AsyncSession) -> dict:
    # Lock the row to avoid losing XP on concurrent requests
    result = await db.execute(select(User).where(User.id == user_id).with_for_update())
    user = result.scalars().first()
    if not user:
        return {}

    old_level = user.level or 1
    _touch_streak(user)
    user.xp_points = (user.xp_points or 0) + xp_amount
    user.level = (user.xp_points // XP_PER_LEVEL) + 1

    await db.commit()
    await db.refresh(user)

    return {
        "xp_earned": xp_amount,
        "total_xp": user.xp_points,
        "level": user.level,
        "leveled_up": user.level > old_level,
        "streak_count": user.streak_count,
    }


async def get_leaderboard(db: AsyncSession, limit: int = 50, current_user_id: int | None = None):
    result = await db.execute(
        select(User)
        .order_by(func.coalesce(User.xp_points, 0).desc(), User.id)
        .limit(limit)
    )
    leaders = [
        {
            "rank": i + 1,
            "display_name": u.display_name or "Anonymous",
            "xp_points": u.xp_points or 0,
            "level": u.level or 1,
            "streak_count": effective_streak(u),
            "is_current_user": u.id == current_user_id,
        }
        for i, u in enumerate(result.scalars().all())
    ]

    user_rank = None
    if current_user_id is not None:
        me = (await db.execute(select(User).where(User.id == current_user_id))).scalars().first()
        if me:
            # Find the rank by counting instead of loading all users into memory
            ahead = await db.execute(
                select(func.count()).select_from(User).where(
                    (func.coalesce(User.xp_points, 0) > (me.xp_points or 0))
                    | ((func.coalesce(User.xp_points, 0) == (me.xp_points or 0)) & (User.id < me.id))
                )
            )
            user_rank = ahead.scalar_one() + 1

    return {"leaders": leaders, "user_rank": user_rank}
