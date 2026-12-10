from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..gamification_service import add_xp
from ..gemini_service import gemini_service
from ..models import User
from ..quota_service import reserved_quota
from ..schemas import SummaryRequest, SummaryResponse

router = APIRouter()


@router.post("/create", response_model=SummaryResponse)
async def create_summary(req: SummaryRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    async with reserved_quota(current_user, "summary_count", db):
        result = await gemini_service.summarize_content(req.content, req.content_type)

    xp_data = await add_xp(current_user.id, 10, db)
    return {
        "title": result.get("title", "Summary"),
        "content": result.get("content", ""),
        "xp_notification": xp_data,
    }
