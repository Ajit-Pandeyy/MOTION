import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.announcements_moderation.models import Announcement
from app.modules.announcements_moderation.schemas import PaginationMeta
from app.modules.announcements_moderation.service import (
    AnnouncementQueryService,
    _to_summary,
    load_announcement_media_map,
)
from app.modules.bookmarks_personalization.models import Bookmark
from app.modules.bookmarks_personalization.schemas import (
    NextMoveResponse,
    RecommendationItemResponse,
    RecommendationListResponse,
)
from app.modules.users_institutions.models import User, UserProfile

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+.#-]{1,30}")
STOPWORDS = {
    "and",
    "the",
    "for",
    "with",
    "into",
    "from",
    "that",
    "this",
    "your",
    "are",
    "will",
    "all",
    "students",
    "student",
}


@dataclass(frozen=True)
class ScoringWeights:
    """Configurable weights summing to a 0-100 scale."""

    preferred_category: float = 18.0
    interest_per_match: float = 8.5
    interest_cap: float = 17.0
    career_per_match: float = 7.0
    career_cap: float = 20.0
    branch_match: float = 8.0
    stage_match: float = 7.0
    deadline_3d: float = 16.0
    deadline_7d: float = 12.0
    deadline_14d: float = 8.0
    deadline_later: float = 4.0
    start_7d: float = 10.0
    start_later: float = 5.0
    fresh_3d: float = 6.0
    fresh_7d: float = 3.0
    bookmark_category_signal: float = 8.0


def _tokenize(text: str | None) -> set[str]:
    if not text:
        return set()
    return {t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS}


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _passes_hard_eligibility(
    announcement: Announcement,
    profile: UserProfile | None,
    now: datetime,
) -> bool:
    """Hard eligibility gate executed before any relevance scoring."""
    # 1. Exclude expired application deadlines (while keeping upcoming workshops/events whose start_at is in the future)
    dl = _aware(announcement.deadline_at)
    st = _aware(announcement.start_at)
    if dl is not None and dl < now:
        if not (announcement.category == "workshops_events" and st is not None and st >= now):
            return False

    # 2. Enforce verified cohort eligibility for COHORT-restricted announcements
    if announcement.visibility == "COHORT" and (profile is None or not profile.cohort_verified):
        return False

    # 3. Enforce explicit branch/year/semester restrictions only when cohort is verified
    if profile is not None and profile.cohort_verified:
        req_branches = [b.lower() for b in (announcement.branches_json or [])]
        if req_branches and profile.branch and profile.branch.lower() not in req_branches:
            return False

        req_years = list(announcement.years_json or [])
        if req_years and profile.graduation_year is not None and profile.graduation_year not in req_years:
            return False

        req_sems = list(announcement.semesters_json or [])
        if req_sems and profile.semester is not None and profile.semester not in req_sems:
            return False

    return True


def score_announcement(
    announcement: Announcement,
    profile: UserProfile | None,
    bookmarked_categories: set[str],
    is_already_bookmarked: bool,
    now: datetime,
    weights: ScoringWeights = ScoringWeights(),
) -> tuple[float, list[str], list[str]]:
    """Compute normalized (0-100) relevance score, evidence-based reasons, and matched criteria."""
    score = 0.0
    reasons: list[str] = []
    matched: list[str] = []

    ann_text = " ".join(
        [
            announcement.title or "",
            announcement.description or "",
            announcement.category or "",
            announcement.subcategory or "",
            " ".join(announcement.tags_json or []),
        ]
    ).lower()
    ann_tokens = _tokenize(ann_text)

    # A. Interest alignment (max 35)
    prefs = (profile.preferences_json or {}) if profile else {}
    pref_cats = set(prefs.get("preferred_categories") or [])
    if announcement.category in pref_cats:
        score += weights.preferred_category
        matched.append(f"category:{announcement.category}")
        reasons.append(f"Matches your preferred category ({announcement.category.replace('_', ' ')})")

    raw_interests: list[str] = []
    for key in ("opportunity_interests", "technology_interests", "career_domains", "learning_interests"):
        raw_interests.extend(prefs.get(key) or [])
    if not raw_interests and profile:
        raw_interests.extend(profile.interests_json or [])

    unique_interest_terms = list(dict.fromkeys(t.strip() for t in raw_interests if t and t.strip()))
    matched_interests: list[str] = []
    for term in unique_interest_terms:
        term_lower = term.lower()
        term_tokens = _tokenize(term_lower)
        if term_lower in ann_text or (term_tokens and term_tokens.issubset(ann_tokens)):
            matched_interests.append(term)

    if matched_interests:
        pts = min(weights.interest_cap, len(matched_interests) * weights.interest_per_match)
        score += pts
        for m in matched_interests[:3]:
            matched.append(f"interest:{m}")
        reasons.append(f"Matches your interests in {', '.join(matched_interests[:2])}")

    # B. Career alignment (max 20)
    career_terms: list[str] = []
    if profile:
        if profile.career_goals:
            career_terms.extend(_tokenize(profile.career_goals))
        for sk in profile.skills_json or []:
            if sk and sk.strip():
                career_terms.append(sk.strip().lower())
    unique_career_terms = list(dict.fromkeys(career_terms))
    matched_career = [t for t in unique_career_terms if t in ann_tokens or t in ann_text]
    # Avoid double counting exact terms or tokens already credited in interests
    interest_token_set = {tok for m in matched_interests for tok in _tokenize(m)} | {
        m.lower() for m in matched_interests
    }
    novel_career = [t for t in matched_career if t not in interest_token_set]
    if novel_career:
        score += min(weights.career_cap, len(novel_career) * weights.career_per_match)
        for c in novel_career[:3]:
            matched.append(f"career:{c}")
        reasons.append(f"Aligns with your skills & career goals ({', '.join(novel_career[:2])})")

    # C. Academic relevance (max 15 — only when announcement explicitly specifies criteria)
    if profile:
        if profile.branch and profile.branch.lower() in [b.lower() for b in (announcement.branches_json or [])]:
            score += weights.branch_match
            matched.append(f"branch:{profile.branch}")
            reasons.append(f"Targets your {profile.branch} branch")
        year_match = profile.graduation_year is not None and profile.graduation_year in (announcement.years_json or [])
        sem_match = profile.semester is not None and profile.semester in (announcement.semesters_json or [])
        if year_match or sem_match:
            score += weights.stage_match
            matched.append("academic_stage")
            reasons.append("Matches your current academic year/semester")

    # D. Urgency & Freshness (max 22; never uses end_at)
    dl = _aware(announcement.deadline_at)
    st = _aware(announcement.start_at)
    if dl is not None and dl >= now:
        days_left = (dl - now).total_seconds() / 86400.0
        if days_left <= 3:
            score += weights.deadline_3d
            reasons.append("Application deadline is within 3 days")
        elif days_left <= 7:
            score += weights.deadline_7d
            reasons.append("Deadline approaching this week")
        elif days_left <= 14:
            score += weights.deadline_14d
            reasons.append("Upcoming deadline within 2 weeks")
        else:
            score += weights.deadline_later
        matched.append("upcoming_deadline")
    elif st is not None and st >= now:
        days_to_start = (st - now).total_seconds() / 86400.0
        score += weights.start_7d if days_to_start <= 7 else weights.start_later
        matched.append("upcoming_event")
        reasons.append("Upcoming scheduled event")

    ref_dt = _aware(announcement.published_at) or _aware(announcement.created_at)
    if ref_dt is not None:
        age_days = (now - ref_dt).total_seconds() / 86400.0
        if age_days <= 3:
            score += weights.fresh_3d
        elif age_days <= 7:
            score += weights.fresh_7d

    # E. Engagement weak signal (max 8 — only from other bookmarked items in same category)
    if not is_already_bookmarked and announcement.category in bookmarked_categories:
        score += weights.bookmark_category_signal
        matched.append(f"saved_pattern:{announcement.category}")
        reasons.append("Similar to announcements you have saved")

    if not reasons:
        reasons.append("Published campus announcement")

    normalized_score = round(min(100.0, max(0.0, score)), 1)
    return normalized_score, reasons, matched


class RecommendationService:
    """Deterministic, privacy-preserving recommendation & Next Moves service."""

    def __init__(self, weights: ScoringWeights = ScoringWeights()) -> None:
        self._weights = weights
        self._ann_service = AnnouncementQueryService()

    def _score_visible(
        self,
        db: Session,
        current_user: User,
        category: str | None = None,
        subcategory: str | None = None,
        q: str | None = None,
    ) -> list[tuple[Announcement, float, list[str], list[str]]]:
        now = datetime.now(UTC)
        visible = self._ann_service._load_visible_shared(db, current_user)
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))

        user_bookmarks = db.scalars(select(Bookmark).where(Bookmark.user_id == current_user.id)).all()
        bookmarked_ann_ids = {b.announcement_id for b in user_bookmarks}
        bookmarked_categories = {a.category for a in visible if a.id in bookmarked_ann_ids}

        q_lower = q.strip().lower() if q and q.strip() else None
        scored: list[tuple[Announcement, float, list[str], list[str]]] = []
        for ann in visible:
            if category and ann.category != category:
                continue
            if subcategory and ann.subcategory != subcategory:
                continue
            if q_lower:
                haystack = f"{ann.title} {ann.description or ''} {ann.organizer or ''}".lower()
                if q_lower not in haystack:
                    continue
            if not _passes_hard_eligibility(ann, profile, now):
                continue

            same_cat_saved = sum(
                1 for a in visible if a.id in bookmarked_ann_ids and a.category == ann.category
            )
            other_saved_cats = (
                bookmarked_categories - {ann.category}
                if ann.id in bookmarked_ann_ids and same_cat_saved <= 1
                else bookmarked_categories
            )
            score, reasons, matched = score_announcement(
                announcement=ann,
                profile=profile,
                bookmarked_categories=other_saved_cats,
                is_already_bookmarked=ann.id in bookmarked_ann_ids,
                now=now,
                weights=self._weights,
            )
            scored.append((ann, score, reasons, matched))

        def _sort_key(entry: tuple[Announcement, float, list[str], list[str]]):
            ann, sc, _, _ = entry
            pub = _aware(ann.published_at) or _aware(ann.created_at) or datetime(1970, 1, 1, tzinfo=UTC)
            return (-sc, -pub.timestamp(), str(ann.id))

        scored.sort(key=_sort_key)
        return scored

    def get_recommendations(
        self,
        db: Session,
        current_user: User,
        category: str | None = None,
        subcategory: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> RecommendationListResponse:
        scored = self._score_visible(db, current_user, category=category, subcategory=subcategory, q=q)
        total_items = len(scored)
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1
        start = (page - 1) * page_size
        slice_items = scored[start : start + page_size]
        media_map = load_announcement_media_map(db, [ann.id for ann, _, _, _ in slice_items])

        return RecommendationListResponse(
            items=[
                RecommendationItemResponse(
                    announcement=_to_summary(ann, media_map.get(ann.id)),
                    relevance_score=sc,
                    reasons=reasons,
                    matched_criteria=matched,
                )
                for ann, sc, reasons, matched in slice_items
            ],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total_items,
                total_pages=total_pages,
                has_next=page < total_pages and total_items > 0,
                has_prev=page > 1,
            ),
        )

    def get_next_moves(
        self,
        db: Session,
        current_user: User,
        limit: int = 3,
    ) -> list[NextMoveResponse]:
        scored = self._score_visible(db, current_user)
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
        now = datetime.now(UTC)

        def _is_actionably_eligible(ann: Announcement) -> bool:
            if profile is None:
                return True
            req_branches = [b.lower() for b in (ann.branches_json or [])]
            if req_branches and profile.branch and profile.branch.lower() not in req_branches:
                return False
            req_years = list(ann.years_json or [])
            if req_years and profile.graduation_year is not None and profile.graduation_year not in req_years:
                return False
            req_sems = list(ann.semesters_json or [])
            if req_sems and profile.semester is not None and profile.semester not in req_sems:
                return False
            return True

        # Prioritize actionable items (deadlines, upcoming starts, or high-relevance opportunities)
        def _action_label(ann: Announcement) -> str:
            dl = _aware(ann.deadline_at)
            st = _aware(ann.start_at)
            if dl is not None and dl >= now:
                return "Apply before deadline"
            if dl is not None and dl < now and st is not None and st >= now:
                return "Event upcoming (registration closed)"
            if st is not None and st >= now:
                return "Register for upcoming event"
            if ann.category == "career_opportunities":
                return "Explore opportunity"
            return "Review announcement"

        actionable = [entry for entry in scored if _is_actionably_eligible(entry[0])]
        top_actionable = actionable[:limit]
        media_map = load_announcement_media_map(db, [ann.id for ann, _, _, _ in top_actionable])
        return [
            NextMoveResponse(
                announcement=_to_summary(ann, media_map.get(ann.id)),
                action_label=_action_label(ann),
                reason=reasons[0],
                relevance_score=sc,
            )
            for ann, sc, reasons, _ in top_actionable
        ]
