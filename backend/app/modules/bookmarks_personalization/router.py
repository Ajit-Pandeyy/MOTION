import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.authentication.dependencies import get_current_user, require_csrf
from app.modules.bookmarks_personalization.schemas import BookmarkItemResponse, BookmarkListResponse
from app.modules.bookmarks_personalization.service import BookmarkService
from app.modules.users_institutions.models import User

router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])
_service = BookmarkService()


@router.get("", response_model=BookmarkListResponse)
def list_my_bookmarks(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BookmarkListResponse:
    return _service.list_bookmarks(db, current_user)


@router.post("/{announcement_id}", response_model=BookmarkItemResponse)
def add_my_bookmark(
    announcement_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> BookmarkItemResponse:
    return _service.add_bookmark(db, current_user, announcement_id)


@router.delete("/{announcement_id}")
def remove_my_bookmark(
    announcement_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    _: None = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return _service.remove_bookmark(db, current_user, announcement_id)
