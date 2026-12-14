from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_next: bool
    has_prev: bool


class AnnouncementSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str | None
    organizer: str | None
    category: str
    subcategory: str | None
    registration_url: str | None
    start_at: datetime | None
    end_at: datetime | None
    deadline_at: datetime | None
    timing_raw_text: str | None
    location: str | None
    mode: str | None
    eligibility_text: str | None
    branches: list[str]
    years: list[int]
    semesters: list[int]
    tags: list[str]
    visibility: str
    published_at: datetime | None


class AnnouncementDetailResponse(AnnouncementSummaryResponse):
    created_at: datetime
    updated_at: datetime


class AnnouncementListResponse(BaseModel):
    items: list[AnnouncementSummaryResponse]
    pagination: PaginationMeta


class CategoryCountResponse(BaseModel):
    category: str
    count: int
