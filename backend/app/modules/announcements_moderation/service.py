import math
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.announcements_moderation.models import Announcement
from app.modules.announcements_moderation.schemas import (
    AnnouncementDetailResponse,
    AnnouncementListResponse,
    AnnouncementMediaItem,
    AnnouncementSummaryResponse,
    CategoryCountResponse,
    PaginationMeta,
)
from app.modules.media.models import AnnouncementMedia, MediaAsset
from app.modules.users_institutions.models import User, UserProfile


def load_announcement_media_map(
    db: Session,
    announcement_ids: list[uuid.UUID],
) -> dict[uuid.UUID, list[AnnouncementMediaItem]]:
    if not announcement_ids:
        return {}
    rows = db.execute(
        select(AnnouncementMedia, MediaAsset)
        .join(MediaAsset, AnnouncementMedia.media_asset_id == MediaAsset.id)
        .where(
            AnnouncementMedia.announcement_id.in_(announcement_ids),
            AnnouncementMedia.moderation_status == "approved",
        )
        .order_by(
            AnnouncementMedia.is_primary.desc(),
            AnnouncementMedia.display_order.asc(),
            AnnouncementMedia.created_at.asc(),
        )
    ).all()
    result: dict[uuid.UUID, list[AnnouncementMediaItem]] = {}
    for am, asset in rows:
        result.setdefault(am.announcement_id, []).append(
            AnnouncementMediaItem(
                id=str(am.id),
                media_asset_id=str(asset.id),
                url=f"/api/v1/media/{asset.id}",
                content_type=asset.content_type,
                width=asset.width,
                height=asset.height,
                is_primary=am.is_primary,
                display_order=am.display_order,
            )
        )
    return result


def _to_summary(a: Announcement, media: list[AnnouncementMediaItem] | None = None) -> AnnouncementSummaryResponse:
    return AnnouncementSummaryResponse(
        id=str(a.id),
        title=a.title,
        description=a.description,
        organizer=a.organizer,
        category=a.category,
        subcategory=a.subcategory,
        registration_url=a.registration_url,
        start_at=a.start_at,
        end_at=a.end_at,
        deadline_at=a.deadline_at,
        timing_raw_text=a.timing_raw_text,
        location=a.location,
        mode=a.mode,
        eligibility_text=a.eligibility_text,
        branches=list(a.branches_json or []),
        years=list(a.years_json or []),
        semesters=list(a.semesters_json or []),
        tags=list(a.tags_json or []),
        visibility=a.visibility,
        published_at=a.published_at,
        media=media if media is not None else [],
    )


def _is_cohort_eligible(announcement: Announcement, profile: UserProfile | None) -> bool:
    """Fail-closed cohort eligibility check; requires admin-verified cohort attributes."""
    if profile is None or not profile.cohort_verified:
        return False

    req_branches = [b.lower() for b in (announcement.branches_json or [])]
    if req_branches:
        if not profile.branch or profile.branch.lower() not in req_branches:
            return False

    req_years = list(announcement.years_json or [])
    if req_years:
        if profile.graduation_year is None or profile.graduation_year not in req_years:
            return False

    req_semesters = list(announcement.semesters_json or [])
    if req_semesters:
        if profile.semester is None or profile.semester not in req_semesters:
            return False

    return True


def _is_visible_in_shared_feed(
    announcement: Announcement,
    current_user: User | None,
    profile: UserProfile | None,
) -> bool:
    if announcement.publication_status != "published":
        return False
    # Never return PERSONAL announcements in the shared feed
    if announcement.visibility == "PERSONAL":
        return False
    if current_user is not None and announcement.institution_id != current_user.institution_id:
        return False
    if announcement.visibility == "PUBLIC":
        return True
    if announcement.visibility == "COHORT":
        # Fail closed when unauthenticated or ineligible
        if current_user is None:
            return False
        return _is_cohort_eligible(announcement, profile)
    return False


def _matches_filters(
    announcement: Announcement,
    q: str | None,
    category: str | None,
    subcategory: str | None,
    branch: str | None,
    year: int | None,
    semester: int | None,
    upcoming_only: bool,
    now: datetime,
) -> bool:
    if category and announcement.category != category:
        return False
    if subcategory and announcement.subcategory != subcategory:
        return False
    if branch:
        branches_lower = [b.lower() for b in (announcement.branches_json or [])]
        if branch.lower() not in branches_lower:
            return False
    if year is not None and year not in (announcement.years_json or []):
        return False
    if semester is not None and semester not in (announcement.semesters_json or []):
        return False
    if upcoming_only:
        dl = announcement.deadline_at
        st = announcement.start_at
        if dl and dl.tzinfo is None:
            dl = dl.replace(tzinfo=UTC)
        if st and st.tzinfo is None:
            st = st.replace(tzinfo=UTC)
        is_upcoming = (dl is not None and dl >= now) or (st is not None and st >= now)
        if not is_upcoming:
            return False
    if q:
        q_lower = q.strip().lower()
        hay = " ".join(
            [
                announcement.title or "",
                announcement.description or "",
                announcement.organizer or "",
                " ".join(announcement.tags_json or []),
            ]
        ).lower()
        if q_lower not in hay:
            return False
    return True


class AnnouncementQueryService:
    """Read-only service enforcing visibility, eligibility, and canonical serialization."""

    def _load_visible_shared(
        self,
        db: Session,
        current_user: User | None,
    ) -> list[Announcement]:
        stmt = select(Announcement).where(
            Announcement.publication_status == "published",
            Announcement.visibility.in_(["PUBLIC", "COHORT"]),
        )
        if current_user is not None:
            stmt = stmt.where(Announcement.institution_id == current_user.institution_id)
        stmt = stmt.order_by(
            Announcement.published_at.desc().nullslast(),
            Announcement.created_at.desc(),
            Announcement.id.desc(),
        )
        candidates = db.scalars(stmt).all()

        profile = (
            db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
            if current_user is not None
            else None
        )
        return [a for a in candidates if _is_visible_in_shared_feed(a, current_user, profile)]

    def list_announcements(
        self,
        db: Session,
        current_user: User | None,
        q: str | None = None,
        category: str | None = None,
        subcategory: str | None = None,
        branch: str | None = None,
        year: int | None = None,
        semester: int | None = None,
        upcoming_only: bool = False,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 20,
    ) -> AnnouncementListResponse:
        now = datetime.now(UTC)
        visible = self._load_visible_shared(db, current_user)
        filtered = [
            a
            for a in visible
            if _matches_filters(
                a,
                q=q,
                category=category,
                subcategory=subcategory,
                branch=branch,
                year=year,
                semester=semester,
                upcoming_only=upcoming_only,
                now=now,
            )
        ]

        if sort == "deadline_asc":
            far_future = datetime(9999, 12, 31, tzinfo=UTC)

            def _dl_key(item: Announcement) -> datetime:
                dt = item.deadline_at or item.start_at
                if dt is None:
                    return far_future
                return dt if dt.tzinfo else dt.replace(tzinfo=UTC)

            filtered.sort(key=_dl_key)

        total_items = len(filtered)
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1
        start = (page - 1) * page_size
        page_items = filtered[start : start + page_size]
        media_map = load_announcement_media_map(db, [a.id for a in page_items])

        return AnnouncementListResponse(
            items=[_to_summary(a, media_map.get(a.id)) for a in page_items],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total_items,
                total_pages=total_pages,
                has_next=page < total_pages and total_items > 0,
                has_prev=page > 1,
            ),
        )

    def get_announcement_detail(
        self,
        db: Session,
        announcement_id: uuid.UUID,
        current_user: User | None,
    ) -> AnnouncementDetailResponse:
        announcement = db.get(Announcement, announcement_id)
        if announcement is None:
            raise NotFoundError("Announcement not found.")

        profile = (
            db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
            if current_user is not None
            else None
        )

        # Allow PERSONAL only for authenticated owner
        if announcement.visibility == "PERSONAL":
            if current_user is None or announcement.owner_user_id != current_user.id:
                raise NotFoundError("Announcement not found.")
        elif not _is_visible_in_shared_feed(announcement, current_user, profile):
            raise NotFoundError("Announcement not found.")

        media_map = load_announcement_media_map(db, [announcement.id])
        summary = _to_summary(announcement, media_map.get(announcement.id))
        return AnnouncementDetailResponse(
            **summary.model_dump(),
            created_at=announcement.created_at,
            updated_at=announcement.updated_at,
        )

    def list_category_counts(
        self,
        db: Session,
        current_user: User | None,
    ) -> list[CategoryCountResponse]:
        visible = self._load_visible_shared(db, current_user)
        counts: dict[str, int] = {}
        for a in visible:
            counts[a.category] = counts.get(a.category, 0) + 1
        return [
            CategoryCountResponse(category=cat, count=cnt)
            for cat, cnt in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
        ]

    def list_upcoming(
        self,
        db: Session,
        current_user: User | None,
        limit: int = 10,
    ) -> list[AnnouncementSummaryResponse]:
        now = datetime.now(UTC)
        visible = self._load_visible_shared(db, current_user)
        upcoming: list[tuple[datetime, Announcement]] = []
        for a in visible:
            # Explicit rule: do NOT treat end_at alone as an application deadline
            target_dt = a.deadline_at or a.start_at
            if target_dt is None:
                continue
            aware_dt = target_dt if target_dt.tzinfo else target_dt.replace(tzinfo=UTC)
            if aware_dt >= now:
                upcoming.append((aware_dt, a))
        upcoming.sort(key=lambda pair: pair[0])
        top = [a for _, a in upcoming[:limit]]
        media_map = load_announcement_media_map(db, [a.id for a in top])
        return [_to_summary(a, media_map.get(a.id)) for a in top]


# Ensure unused sqlalchemy helpers are not flagged if imported later
_ = (func, or_)
