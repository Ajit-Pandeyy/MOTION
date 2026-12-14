import hashlib
import re
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.announcements_moderation.models import Announcement
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.ingestion_sync.models import SourceMessage

NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def normalize_title(title: str) -> str:
    return NON_ALNUM_RE.sub(" ", title.lower()).strip()


def compute_candidate_fingerprint(
    title: str,
    organizer: str | None = None,
    registration_url: str | None = None,
    deadline_at: datetime | None = None,
) -> str:
    norm_title = normalize_title(title)
    norm_org = normalize_title(organizer or "")
    norm_url = (registration_url or "").strip().lower()
    deadline_str = deadline_at.date().isoformat() if deadline_at else ""
    basis = "|".join([norm_title, norm_org, norm_url, deadline_str])
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def has_processed_content_duplicate(
    db: Session,
    owner_user_id: uuid.UUID,
    content_fingerprint: str,
    exclude_source_id: uuid.UUID,
    institution_id: uuid.UUID | None = None,
) -> SourceMessage | None:
    """Return an earlier processed SourceMessage with the exact same content fingerprint."""
    scope_filter = (
        SourceMessage.institution_id == institution_id
        if institution_id is not None
        else SourceMessage.owner_user_id == owner_user_id
    )
    return db.scalar(
        select(SourceMessage).where(
            scope_filter,
            SourceMessage.content_fingerprint == content_fingerprint,
            SourceMessage.id != exclude_source_id,
        )
    )


def find_matching_announcement(
    db: Session,
    institution_id: uuid.UUID,
    canonical_fingerprint: str,
    registration_url: str | None,
    title: str,
) -> Announcement | None:
    by_fp = db.scalar(
        select(Announcement).where(
            Announcement.institution_id == institution_id,
            Announcement.canonical_fingerprint == canonical_fingerprint,
        )
    )
    if by_fp is not None:
        return by_fp

    if registration_url:
        by_url = db.scalar(
            select(Announcement).where(
                Announcement.institution_id == institution_id,
                Announcement.registration_url == registration_url,
            )
        )
        if by_url is not None and normalize_title(by_url.title) == normalize_title(title):
            return by_url

    return None


def find_existing_candidate_by_fingerprint(
    db: Session,
    institution_id: uuid.UUID,
    candidate_fingerprint: str,
) -> AnnouncementCandidate | None:
    return db.scalar(
        select(AnnouncementCandidate).where(
            AnnouncementCandidate.institution_id == institution_id,
            AnnouncementCandidate.candidate_fingerprint == candidate_fingerprint,
        )
    )
