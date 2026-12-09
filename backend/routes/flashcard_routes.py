from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..gamification_service import add_xp
from ..gemini_service import gemini_service
from ..models import User
from ..quota_service import reserved_quota
from ..schemas import FlashcardGenerateRequest, FlashcardGenerateResponse
from ..upload_utils import read_image_upload

router = APIRouter()


@router.post("/generate", response_model=FlashcardGenerateResponse)
async def generate_flashcards(req: FlashcardGenerateRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    async with reserved_quota(current_user, "flashcard_count", db):
        cards_data = await gemini_service.generate_flashcards(req.notes_text, req.count)

    xp_data = await add_xp(current_user.id, 20, db)
    return {"cards": cards_data, "xp_notification": xp_data}


@router.post("/generate-from-image", response_model=FlashcardGenerateResponse)
async def generate_from_image(file: UploadFile = File(...), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    image_bytes, mime_type = await read_image_upload(file)

    async with reserved_quota(current_user, "flashcard_count", db):
        extracted_text = await gemini_service.analyze_image(image_bytes, mime_type)
        cards_data = await gemini_service.generate_flashcards(extracted_text[:10_000], 5)

    xp_data = await add_xp(current_user.id, 20, db)
    return {"cards": cards_data, "xp_notification": xp_data}
