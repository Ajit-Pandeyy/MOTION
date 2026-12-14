from datetime import datetime

from pydantic import BaseModel

from app.modules.announcements_moderation.schemas import (
    AnnouncementSummaryResponse,
    PaginationMeta,
)


class BookmarkItemResponse(BaseModel):
    announcement_id: str
    created_at: datetime
    announcement: AnnouncementSummaryResponse


class BookmarkListResponse(BaseModel):
    items: list[BookmarkItemResponse]
    total: int


class RecommendationItemResponse(BaseModel):
    announcement: AnnouncementSummaryResponse
    relevance_score: float
    reasons: list[str]
    matched_criteria: list[str]


class RecommendationListResponse(BaseModel):
    items: list[RecommendationItemResponse]
    pagination: PaginationMeta


class NextMoveResponse(BaseModel):
    announcement: AnnouncementSummaryResponse
    action_label: str
    reason: str
    relevance_score: float
