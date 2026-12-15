import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.announcements_moderation.models import Announcement
from app.modules.announcements_moderation.service import (
    _is_visible_in_shared_feed,
    _to_summary,
    load_announcement_media_map,
)
from app.modules.bookmarks_personalization.models import Bookmark
from app.modules.bookmarks_personalization.schemas import BookmarkItemResponse, BookmarkListResponse
from app.modules.users_institutions.models import User, UserProfile


class BookmarkService:
    """Owner-scoped persistent bookmarks with visibility enforcement."""

    def _can_user_access_announcement(
        self,
        db: Session,
        user: User,
        announcement: Announcement,
    ) -> bool:
        if announcement.visibility == "PERSONAL":
            return announcement.owner_user_id == user.id and announcement.institution_id == user.institution_id
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
        return _is_visible_in_shared_feed(announcement, user, profile)

    def list_bookmarks(self, db: Session, current_user: User) -> BookmarkListResponse:
        rows = db.execute(
            select(Bookmark, Announcement)
            .join(Announcement, Bookmark.announcement_id == Announcement.id)
            .where(Bookmark.user_id == current_user.id)
            .order_by(Bookmark.created_at.desc())
        ).all()

        visible_rows = [(bm, ann) for bm, ann in rows if self._can_user_access_announcement(db, current_user, ann)]
        media_map = load_announcement_media_map(db, [ann.id for _, ann in visible_rows])
        items: list[BookmarkItemResponse] = [
            BookmarkItemResponse(
                announcement_id=str(bm.announcement_id),
                created_at=bm.created_at,
                announcement=_to_summary(ann, media_map.get(ann.id)),
            )
            for bm, ann in visible_rows
        ]
        return BookmarkListResponse(items=items, total=len(items))

    def add_bookmark(
        self,
        db: Session,
        current_user: User,
        announcement_id: uuid.UUID,
    ) -> BookmarkItemResponse:
        ann = db.get(Announcement, announcement_id)
        if ann is None or not self._can_user_access_announcement(db, current_user, ann):
            raise NotFoundError("Announcement not found.")

        existing = db.scalar(
            select(Bookmark).where(
                Bookmark.user_id == current_user.id,
                Bookmark.announcement_id == announcement_id,
            )
        )
        if existing is None:
            existing = Bookmark(user_id=current_user.id, announcement_id=announcement_id)
            db.add(existing)
            db.commit()
            db.refresh(existing)

        media_map = load_announcement_media_map(db, [ann.id])
        return BookmarkItemResponse(
            announcement_id=str(existing.announcement_id),
            created_at=existing.created_at,
            announcement=_to_summary(ann, media_map.get(ann.id)),
        )

    def remove_bookmark(
        self,
        db: Session,
        current_user: User,
        announcement_id: uuid.UUID,
    ) -> dict[str, str]:
        existing = db.scalar(
            select(Bookmark).where(
                Bookmark.user_id == current_user.id,
                Bookmark.announcement_id == announcement_id,
            )
        )
        if existing is not None:
            db.delete(existing)
            db.commit()
        return {"status": "removed", "announcement_id": str(announcement_id)}
