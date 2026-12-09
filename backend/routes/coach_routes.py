from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..gamification_service import add_xp
from ..gemini_service import gemini_service
from ..models import User
from ..quota_service import reserved_quota
from ..schemas import CoachMessage, CoachResponse

router = APIRouter()


@router.post("/chat", response_model=CoachResponse)
async def chat(req: CoachMessage, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    async with reserved_quota(current_user, "ai_coach_count", db):
        history = [h.model_dump() for h in req.history]
        reply = await gemini_service.chat_coach(req.message, history)

    xp_data = await add_xp(current_user.id, 10, db)
    return {"reply": reply, "xp_notification": xp_data}
