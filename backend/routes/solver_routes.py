from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..gamification_service import add_xp
from ..gemini_service import gemini_service
from ..models import User
from ..quota_service import reserved_quota
from ..schemas import SolverResponse
from ..upload_utils import read_image_upload

router = APIRouter()


@router.post("/solve", response_model=SolverResponse)
async def solve_question(file: UploadFile = File(...), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    image_bytes, mime_type = await read_image_upload(file)

    async with reserved_quota(current_user, "image_upload_count", db):
        result = await gemini_service.solve_question(image_bytes, mime_type)

    xp_data = await add_xp(current_user.id, 15, db)
    return {"solution": result["solution"], "xp_notification": xp_data}
