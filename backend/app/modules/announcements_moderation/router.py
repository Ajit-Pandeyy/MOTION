import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.announcements_moderation.schemas import (
    AnnouncementDetailResponse,
    AnnouncementListResponse,
    AnnouncementSummaryResponse,
    CategoryCountResponse,
)
from app.modules.announcements_moderation.service import AnnouncementQueryService
from app.modules.authentication.dependencies import get_optional_current_user
from app.modules.users_institutions.models import User

router = APIRouter(prefix="/announcements", tags=["announcements"])
_service = AnnouncementQueryService()


@router.get("", response_model=AnnouncementListResponse)
def list_announcements(
    q: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=64),
    subcategory: str | None = Query(default=None, max_length=64),
    branch: str | None = Query(default=None, max_length=100),
    year: int | None = Query(default=None, ge=2020, le=2035),
    semester: int | None = Query(default=None, ge=1, le=8),
    upcoming_only: bool = Query(default=False),
    sort: Literal["newest", "deadline_asc"] = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> AnnouncementListResponse:
    return _service.list_announcements(
        db=db,
        current_user=current_user,
        q=q,
        category=category,
        subcategory=subcategory,
        branch=branch,
        year=year,
        semester=semester,
        upcoming_only=upcoming_only,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/categories", response_model=list[CategoryCountResponse])
def list_announcement_categories(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> list[CategoryCountResponse]:
    return _service.list_category_counts(db=db, current_user=current_user)


@router.get("/upcoming", response_model=list[AnnouncementSummaryResponse])
def list_upcoming_announcements(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> list[AnnouncementSummaryResponse]:
    return _service.list_upcoming(db=db, current_user=current_user, limit=limit)


@router.get("/{announcement_id}", response_model=AnnouncementDetailResponse)
def get_announcement_detail(
    announcement_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> AnnouncementDetailResponse:
    return _service.get_announcement_detail(
        db=db,
        announcement_id=announcement_id,
        current_user=current_user,
    )
