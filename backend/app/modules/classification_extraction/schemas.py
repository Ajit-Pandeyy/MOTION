from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AnnouncementCategory = Literal[
    "hackathon",
    "internship",
    "open_source",
    "event",
    "workshop",
    "academic",
    "administrative",
    "achievement",
    "other",
]

EventMode = Literal["online", "offline", "hybrid"]


class ExtractedAnnouncementItem(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    description: str | None = None
    organizer: str | None = None
    category: AnnouncementCategory = "other"
    registration_url: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    deadline_at: datetime | None = None
    timing_raw_text: str | None = None
    location: str | None = None
    mode: EventMode | None = None
    eligibility_text: str | None = None
    branches: list[str] = Field(default_factory=list)
    years: list[int] = Field(default_factory=list)
    semesters: list[int] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class ExtractionOutput(BaseModel):
    announcements: list[ExtractedAnnouncementItem] = Field(default_factory=list)
