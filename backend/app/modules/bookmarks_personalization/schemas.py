from datetime import datetime

from pydantic import BaseModel

from app.modules.announcements_moderation.schemas import AnnouncementSummaryResponse


class BookmarkItemResponse(BaseModel):
    announcement_id: str
    created_at: datetime
    announcement: AnnouncementSummaryResponse


class BookmarkListResponse(BaseModel):
    items: list[BookmarkItemResponse]
    total: int
