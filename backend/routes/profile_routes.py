from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..gamification_service import XP_PER_LEVEL, effective_streak, get_leaderboard
from ..models import User
from ..quota_service import get_quota_info
from ..schemas import LeaderboardResponse, ProfileResponse, UserInfo

router = APIRouter()


@router.get("/", response_model=ProfileResponse)
async def get_profile(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    quotas = await get_quota_info(current_user.id, current_user.plan_type, db)
    xp_current_level = (current_user.xp_points or 0) % XP_PER_LEVEL
    user = UserInfo.model_validate(current_user).model_copy(update={"streak_count": effective_streak(current_user)})
    return {
        "user": user,
        "quotas": quotas,
        "xp_current_level": xp_current_level,
        "xp_to_next_level": XP_PER_LEVEL - xp_current_level,
    }


@router.get("/leaderboard", response_model=LeaderboardResponse)
async def leaderboard(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await get_leaderboard(db, current_user_id=current_user.id)
