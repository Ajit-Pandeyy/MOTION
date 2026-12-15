import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import MotionError, NotFoundError
from app.modules.announcements_moderation.models import Announcement
from app.modules.announcements_moderation.service import _is_visible_in_shared_feed
from app.modules.authentication.dependencies import get_current_user
from app.modules.media.models import AnnouncementMedia, MediaAsset
from app.modules.media.storage import LocalMediaStorage
from app.modules.users_institutions.models import User, UserProfile

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/{media_id}")
def get_protected_media(
    media_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    asset = db.get(MediaAsset, media_id)
    if asset is None or asset.institution_id != current_user.institution_id:
        raise NotFoundError("Media asset not found.")

    if current_user.role not in ("admin", "moderator"):
        rows = db.execute(
            select(Announcement)
            .join(AnnouncementMedia, AnnouncementMedia.announcement_id == Announcement.id)
            .where(
                AnnouncementMedia.media_asset_id == asset.id,
                AnnouncementMedia.moderation_status == "approved",
                Announcement.publication_status == "published",
                Announcement.institution_id == current_user.institution_id,
            )
        ).scalars().all()

        if not rows:
            raise MotionError("Media is not approved for student viewing.", code="forbidden", status_code=403)

        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
        allowed = False
        for ann in rows:
            if ann.visibility == "PERSONAL":
                if ann.owner_user_id == current_user.id:
                    allowed = True
                    break
            elif _is_visible_in_shared_feed(ann, current_user, profile):
                allowed = True
                break
        if not allowed:
            raise MotionError("You do not have permission to access this media.", code="forbidden", status_code=403)

    storage = LocalMediaStorage(settings.media_storage_dir)
    try:
        content = storage.get(asset.storage_key)
    except FileNotFoundError as exc:
        raise NotFoundError("Media file not found in storage.") from exc

    return Response(
        content=content,
        media_type=asset.content_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
