from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..gamification_service import add_xp
from ..gemini_service import gemini_service
from ..models import User
from ..quota_service import reserved_quota
from ..schemas import QuizGenerateRequest, QuizResponse

router = APIRouter()


@router.post("/generate", response_model=QuizResponse)
async def generate_quiz(req: QuizGenerateRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    async with reserved_quota(current_user, "quiz_count", db):
        questions = await gemini_service.generate_quiz(req.subject, req.grade_level, req.topic, req.question_count)

    xp_data = await add_xp(current_user.id, 35, db)

    return {
        "questions": questions,
        "subject": req.subject,
        "topic": req.topic,
        "xp_notification": xp_data,
    }
