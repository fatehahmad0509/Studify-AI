from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

MAX_PASSWORD_BYTES = 72  # bcrypt silently truncates beyond this limit


class UserInfo(BaseModel):
    id: int
    email: str
    display_name: Optional[str] = None
    plan_type: str
    joined_at: datetime
    xp_points: int = 0
    level: int = 1
    streak_count: int = 0
    model_config = ConfigDict(from_attributes=True)


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    display_name: str = Field(min_length=1, max_length=50)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, v: str) -> str:
        if len(v.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValueError(f"Password can be at most {MAX_PASSWORD_BYTES} bytes.")
        return v

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Display name cannot be empty.")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo


class XpNotification(BaseModel):
    xp_earned: int
    total_xp: int
    level: int
    leveled_up: bool = False
    streak_count: int = 0


class FlashcardResponse(BaseModel):
    front_text: str
    back_text: str


class FlashcardGenerateResponse(BaseModel):
    cards: List[FlashcardResponse]
    xp_notification: Optional[XpNotification] = None


class FlashcardGenerateRequest(BaseModel):
    notes_text: str = Field(min_length=1, max_length=10_000)
    count: int = Field(default=5, ge=1, le=10)


class SolverResponse(BaseModel):
    solution: str
    xp_notification: Optional[XpNotification] = None


class SummaryRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    content_type: Literal["text", "url"] = "text"


class SummaryResponse(BaseModel):
    title: str
    content: str
    xp_notification: Optional[XpNotification] = None


class QuizGenerateRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    grade_level: str = Field(min_length=1, max_length=100)
    topic: str = Field(min_length=1, max_length=300)
    question_count: int = Field(default=5, ge=1, le=10)


class QuizQuestion(BaseModel):
    question: str
    options: List[str]
    correct_answer: int
    explanation: str = ""


class QuizResponse(BaseModel):
    questions: List[QuizQuestion]
    subject: str
    topic: str
    xp_notification: Optional[XpNotification] = None


class CoachHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4_000)


class CoachMessage(BaseModel):
    message: str = Field(min_length=1, max_length=2_000)
    history: List[CoachHistoryItem] = Field(default_factory=list, max_length=20)


class CoachResponse(BaseModel):
    reply: str
    xp_notification: Optional[XpNotification] = None


class QuotaInfo(BaseModel):
    flashcard_count: int
    flashcard_limit: int
    image_upload_count: int
    image_upload_limit: int
    ai_coach_count: int
    ai_coach_limit: int
    quiz_count: int
    quiz_limit: int
    summary_count: int
    summary_limit: int


class ProfileResponse(BaseModel):
    user: UserInfo
    quotas: QuotaInfo
    xp_current_level: int = 0
    xp_to_next_level: int = 100


class LeaderboardEntry(BaseModel):
    rank: int
    display_name: str
    xp_points: int
    level: int
    streak_count: int
    is_current_user: bool = False


class LeaderboardResponse(BaseModel):
    leaders: List[LeaderboardEntry]
    user_rank: Optional[int] = None
