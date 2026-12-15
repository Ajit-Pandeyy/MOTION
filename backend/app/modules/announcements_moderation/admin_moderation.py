import math
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import MotionError, NotFoundError
from app.modules.announcements_moderation.models import (
    Announcement,
    AnnouncementSource,
    ModerationEvent,
)
from app.modules.announcements_moderation.schemas import AnnouncementMediaItem, PaginationMeta
from app.modules.announcements_moderation.service import load_announcement_media_map
from app.modules.authentication.dependencies import require_csrf, require_roles
from app.modules.background_jobs.models import AuditLog
from app.modules.classification_extraction.llm_adapter import MockLLMAdapter, classify_category_rule
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.classification_extraction.schemas import AnnouncementCategory, EventMode
from app.modules.deduplication.service import compute_candidate_fingerprint, find_matching_announcement
from app.modules.email_normalization.service import normalize_email
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.media.models import AnnouncementMedia, CandidateMedia, MediaAsset, SourceMessageMedia
from app.modules.media.service import MediaService
from app.modules.users_institutions.models import User
from app.modules.validation_privacy.service import redact_pii

VisibilityOption = Literal["PUBLIC", "COHORT", "PERSONAL"]


class SafeSourceProvenance(BaseModel):
    source_message_id: str
    sender_email: str
    subject: str
    received_at: datetime
    extracted_urls: list[str]
    source_type: str


class CandidateSummaryResponse(BaseModel):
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
    confidence: float
    privacy_flags: list[str]
    review_status: str
    created_at: datetime


class CandidateMediaItem(BaseModel):
    media_asset_id: str
    url: str
    original_filename: str | None
    content_type: str
    width: int | None
    height: int | None
    is_likely_non_content: bool
    is_selected: bool
    is_primary: bool
    display_order: int


class UpdateMediaSelectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selected_media_ids: list[str]
    primary_media_id: str | None = None


class AdminAnnouncementMediaResponse(BaseModel):
    selected: list[AnnouncementMediaItem]
    available: list[CandidateMediaItem]


class CandidateDetailResponse(CandidateSummaryResponse):
    source: SafeSourceProvenance | None = None
    media: list[CandidateMediaItem] = []


class CandidateListResponse(BaseModel):
    items: list[CandidateSummaryResponse]
    pagination: PaginationMeta


class CandidateUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=2, max_length=300)
    description: str | None = None
    organizer: str | None = Field(default=None, max_length=200)
    category: AnnouncementCategory | None = None
    subcategory: str | None = Field(default=None, max_length=64)
    registration_url: str | None = Field(default=None, max_length=1000)
    start_at: datetime | None = None
    end_at: datetime | None = None
    deadline_at: datetime | None = None
    timing_raw_text: str | None = Field(default=None, max_length=500)
    location: str | None = Field(default=None, max_length=300)
    mode: EventMode | None = None
    eligibility_text: str | None = None
    branches: list[str] | None = None
    years: list[int] | None = None
    semesters: list[int] | None = None
    tags: list[str] | None = None


class PublishCandidateRequest(CandidateUpdateRequest):
    visibility: VisibilityOption = "PUBLIC"
    reason: str | None = Field(default=None, max_length=500)
    selected_media_ids: list[str] | None = None
    primary_media_id: str | None = None


class RejectCandidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class AdminAnnouncementUpdateRequest(CandidateUpdateRequest):
    visibility: VisibilityOption | None = None
    reason: str | None = Field(default=None, max_length=500)


class AdminAnnouncementResponse(BaseModel):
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
    publication_status: str
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    media: list[AnnouncementMediaItem] = []


class AdminAnnouncementListResponse(BaseModel):
    items: list[AdminAnnouncementResponse]
    pagination: PaginationMeta


def _paginate(items: list, page: int, page_size: int) -> tuple[list, PaginationMeta]:
    total_items = len(items)
    total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1
    start = (page - 1) * page_size
    return items[start : start + page_size], PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages and total_items > 0,
        has_prev=page > 1,
    )


def _to_candidate_summary(c: AnnouncementCandidate) -> CandidateSummaryResponse:
    return CandidateSummaryResponse(
        id=str(c.id),
        title=c.title,
        description=c.description,
        organizer=c.organizer,
        category=c.category,
        subcategory=c.subcategory,
        registration_url=c.registration_url,
        start_at=c.start_at,
        end_at=c.end_at,
        deadline_at=c.deadline_at,
        timing_raw_text=c.timing_raw_text,
        location=c.location,
        mode=c.mode,
        eligibility_text=c.eligibility_text,
        branches=list(c.branches_json or []),
        years=list(c.years_json or []),
        semesters=list(c.semesters_json or []),
        tags=list(c.tags_json or []),
        confidence=float(c.confidence or 0.0),
        privacy_flags=list(c.privacy_flags_json or []),
        review_status=c.review_status,
        created_at=c.created_at,
    )


def _to_admin_announcement(
    a: Announcement,
    media: list[AnnouncementMediaItem] | None = None,
) -> AdminAnnouncementResponse:
    return AdminAnnouncementResponse(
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
        publication_status=a.publication_status,
        published_at=a.published_at,
        created_at=a.created_at,
        updated_at=a.updated_at,
        media=media if media is not None else [],
    )


def _apply_candidate_edits(c: AnnouncementCandidate, payload: CandidateUpdateRequest) -> None:
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        c.title = payload.title.strip()
    if "description" in fields:
        c.description = payload.description
    if "organizer" in fields:
        c.organizer = payload.organizer.strip() if payload.organizer else None
    if "category" in fields and payload.category is not None:
        c.category = payload.category
    if "subcategory" in fields:
        c.subcategory = payload.subcategory
    if "registration_url" in fields:
        c.registration_url = payload.registration_url
    if "start_at" in fields:
        c.start_at = payload.start_at
    if "end_at" in fields:
        c.end_at = payload.end_at
    if "deadline_at" in fields:
        c.deadline_at = payload.deadline_at
    if "timing_raw_text" in fields:
        c.timing_raw_text = payload.timing_raw_text
    if "location" in fields:
        c.location = payload.location
    if "mode" in fields:
        c.mode = payload.mode
    if "eligibility_text" in fields:
        c.eligibility_text = payload.eligibility_text
    if "branches" in fields and payload.branches is not None:
        c.branches_json = payload.branches
    if "years" in fields and payload.years is not None:
        c.years_json = payload.years
    if "semesters" in fields and payload.semesters is not None:
        c.semesters_json = payload.semesters
    if "tags" in fields and payload.tags is not None:
        c.tags_json = payload.tags


class AdminModerationService:
    def _get_candidate(self, db: Session, actor: User, candidate_id: uuid.UUID) -> AnnouncementCandidate:
        c = db.get(AnnouncementCandidate, candidate_id)
        if c is None or c.institution_id != actor.institution_id:
            raise NotFoundError("Announcement candidate not found.")
        return c

    def list_candidates(
        self,
        db: Session,
        actor: User,
        *,
        review_status: str | None = "pending",
        category: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> CandidateListResponse:
        stmt = select(AnnouncementCandidate).where(AnnouncementCandidate.institution_id == actor.institution_id)
        if review_status:
            stmt = stmt.where(AnnouncementCandidate.review_status == review_status)
        if category:
            stmt = stmt.where(AnnouncementCandidate.category == category)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(or_(AnnouncementCandidate.title.ilike(term), AnnouncementCandidate.organizer.ilike(term)))
        stmt = stmt.order_by(AnnouncementCandidate.created_at.desc())
        rows = list(db.scalars(stmt).all())
        page_rows, meta = _paginate(rows, page, page_size)
        return CandidateListResponse(items=[_to_candidate_summary(c) for c in page_rows], pagination=meta)

    def get_candidate(self, db: Session, actor: User, candidate_id: uuid.UUID) -> CandidateDetailResponse:
        c = self._get_candidate(db, actor, candidate_id)
        src = db.get(SourceMessage, c.source_message_id)
        safe_src = None
        if src is not None and src.institution_id == actor.institution_id:
            safe_src = SafeSourceProvenance(
                source_message_id=str(src.id),
                sender_email=src.sender_email,
                subject=src.subject,
                received_at=src.received_at,
                extracted_urls=list(src.extracted_urls_json or []),
                source_type="microsoft_graph" if src.mail_connection_id else "manual_import",
            )
        base = _to_candidate_summary(c)
        media_items = self._load_candidate_media_items(db, c)
        if not media_items:
            try:
                added = MediaService(get_settings()).attach_source_media_to_candidates(db, c.source_message_id)
                if added > 0:
                    db.commit()
                    media_items = self._load_candidate_media_items(db, c)
            except IntegrityError:
                db.rollback()
                media_items = self._load_candidate_media_items(db, c)
        return CandidateDetailResponse(**base.model_dump(), source=safe_src, media=media_items)

    def re_evaluate_candidate(
        self,
        db: Session,
        actor: User,
        candidate_id: uuid.UUID,
    ) -> CandidateDetailResponse:
        c = self._get_candidate(db, actor, candidate_id)
        if c.review_status != "pending":
            raise MotionError(
                f"Only pending candidates can be re-evaluated (current status: '{c.review_status}').",
                code="invalid_candidate_state",
                status_code=409,
            )
        src = db.get(SourceMessage, c.source_message_id)
        if src is None or src.institution_id != actor.institution_id:
            raise NotFoundError("Source message not found.")

        norm = normalize_email(src.subject, src.raw_body_text)
        redacted_body, _ = redact_pii(norm.normalized_text)
        extracted = MockLLMAdapter().extract(
            subject=src.subject,
            redacted_text=redacted_body,
            sender_name=src.sender_name,
            urls=norm.extracted_urls,
            institution_timezone="Asia/Kolkata",
        )
        if len(extracted.output.announcements) == 1:
            item = extracted.output.announcements[0]
            c.title = item.title
            c.description = item.description
            c.organizer = item.organizer
            c.category = item.category
            c.subcategory = item.subcategory
            c.registration_url = item.registration_url
            c.start_at = item.start_at
            c.end_at = item.end_at
            c.deadline_at = item.deadline_at
            c.timing_raw_text = item.timing_raw_text
            c.location = item.location
            c.mode = item.mode
            c.eligibility_text = item.eligibility_text
            c.branches_json = item.branches
            c.years_json = item.years
            c.semesters_json = item.semesters
            c.tags_json = item.tags
            c.confidence = item.confidence
        else:
            cat, sub, rule_tags = classify_category_rule(f"{c.title}\n{c.description or ''}")
            c.category = cat
            c.subcategory = sub
            existing_tags = list(c.tags_json or [])
            c.tags_json = list(dict.fromkeys([*rule_tags, *existing_tags]))[:12]

        c.candidate_fingerprint = compute_candidate_fingerprint(
            c.title, c.organizer, c.registration_url, c.deadline_at
        )
        MediaService(get_settings()).attach_source_media_to_candidates(db, src.id)
        db.add(
            ModerationEvent(
                institution_id=actor.institution_id,
                candidate_id=c.id,
                actor_user_id=actor.id,
                action="candidate_reevaluated",
                previous_status=c.review_status,
                new_status=c.review_status,
            )
        )
        db.add(
            AuditLog(
                institution_id=actor.institution_id,
                actor_user_id=actor.id,
                action="candidate_reevaluated",
                resource_type="announcement_candidate",
                resource_id=str(c.id),
                metadata_json={"category": c.category, "subcategory": c.subcategory},
            )
        )
        db.commit()
        return self.get_candidate(db, actor, c.id)

    def _load_candidate_media_items(self, db: Session, c: AnnouncementCandidate) -> list[CandidateMediaItem]:
        rows = db.execute(
            select(CandidateMedia, MediaAsset)
            .join(MediaAsset, CandidateMedia.media_asset_id == MediaAsset.id)
            .where(CandidateMedia.candidate_id == c.id)
            .order_by(CandidateMedia.display_order.asc(), CandidateMedia.created_at.asc())
        ).all()
        if not rows:
            return []
        src_media = db.execute(
            select(SourceMessageMedia).where(SourceMessageMedia.source_message_id == c.source_message_id)
        ).scalars().all()
        name_by_asset = {sm.media_asset_id: sm.original_filename for sm in src_media}
        return [
            CandidateMediaItem(
                media_asset_id=str(asset.id),
                url=f"/api/v1/media/{asset.id}",
                original_filename=name_by_asset.get(asset.id),
                content_type=asset.content_type,
                width=asset.width,
                height=asset.height,
                is_likely_non_content=asset.is_likely_non_content,
                is_selected=cm.is_selected,
                is_primary=cm.is_primary,
                display_order=cm.display_order,
            )
            for cm, asset in rows
        ]

    def _apply_candidate_media_selection(
        self,
        db: Session,
        c: AnnouncementCandidate,
        selected_media_ids: list[str],
        primary_media_id: str | None,
    ) -> list[CandidateMediaItem]:
        rows = db.execute(
            select(CandidateMedia).where(CandidateMedia.candidate_id == c.id)
        ).scalars().all()
        selected_set = set(selected_media_ids)
        primary_id = primary_media_id if primary_media_id in selected_set else None
        if primary_id is None and selected_media_ids:
            for mid in selected_media_ids:
                if any(str(r.media_asset_id) == mid for r in rows):
                    primary_id = mid
                    break
        for r in rows:
            mid = str(r.media_asset_id)
            r.is_selected = mid in selected_set
            r.is_primary = r.is_selected and (mid == primary_id)
        db.flush()
        return self._load_candidate_media_items(db, c)

    def update_candidate_media(
        self,
        db: Session,
        actor: User,
        candidate_id: uuid.UUID,
        payload: UpdateMediaSelectionRequest,
    ) -> list[CandidateMediaItem]:
        c = self._get_candidate(db, actor, candidate_id)
        items = self._apply_candidate_media_selection(
            db, c, payload.selected_media_ids, payload.primary_media_id
        )
        db.commit()
        return items

    def update_candidate(
        self,
        db: Session,
        actor: User,
        candidate_id: uuid.UUID,
        payload: CandidateUpdateRequest,
    ) -> CandidateSummaryResponse:
        c = self._get_candidate(db, actor, candidate_id)
        if c.review_status in ("published", "rejected"):
            raise MotionError(
                f"Cannot edit a candidate with status '{c.review_status}'.",
                code="invalid_candidate_state",
                status_code=409,
            )
        _apply_candidate_edits(c, payload)
        c.candidate_fingerprint = compute_candidate_fingerprint(
            c.title, c.organizer, c.registration_url, c.deadline_at
        )
        db.add(
            ModerationEvent(
                institution_id=actor.institution_id,
                candidate_id=c.id,
                actor_user_id=actor.id,
                action="candidate_edited",
                previous_status=c.review_status,
                new_status=c.review_status,
            )
        )
        db.commit()
        db.refresh(c)
        return _to_candidate_summary(c)

    def publish_candidate(
        self,
        db: Session,
        actor: User,
        candidate_id: uuid.UUID,
        payload: PublishCandidateRequest,
    ) -> AdminAnnouncementResponse:
        c = self._get_candidate(db, actor, candidate_id)
        if c.review_status != "pending":
            raise MotionError(
                f"Candidate is already '{c.review_status}' and cannot be published again.",
                code="invalid_candidate_state",
                status_code=409,
            )

        _apply_candidate_edits(c, payload)

        # Prevent personal/sensitive flagged content from being broadcast to ANY shared audience
        flags = set(c.privacy_flags_json or [])
        if payload.visibility in ("PUBLIC", "COHORT") and (
            "personal_only" in flags or "private_student_notice" in flags
        ):
            raise MotionError(
                "Candidates flagged as personal notices cannot be published to PUBLIC or COHORT visibility.",
                code="privacy_policy_violation",
                status_code=400,
            )

        fp = compute_candidate_fingerprint(c.title, c.organizer, c.registration_url, c.deadline_at)
        c.candidate_fingerprint = fp

        # Atomic claim on pending candidate to prevent concurrent duplicate publication
        claim = db.execute(
            update(AnnouncementCandidate)
            .where(
                AnnouncementCandidate.id == c.id,
                AnnouncementCandidate.institution_id == actor.institution_id,
                AnnouncementCandidate.review_status == "pending",
            )
            .values(review_status="published")
        )
        if claim.rowcount != 1:
            db.rollback()
            raise MotionError(
                "Candidate was moderated concurrently; please refresh.",
                code="concurrent_moderation_conflict",
                status_code=409,
            )

        now = datetime.now(UTC)
        existing = find_matching_announcement(db, actor.institution_id, fp, c.registration_url, c.title)
        if existing is None:
            ann = Announcement(
                institution_id=actor.institution_id,
                owner_user_id=c.owner_user_id if payload.visibility == "PERSONAL" else None,
                canonical_fingerprint=fp,
                title=c.title,
                description=c.description,
                organizer=c.organizer,
                category=c.category,
                subcategory=c.subcategory,
                registration_url=c.registration_url,
                start_at=c.start_at,
                end_at=c.end_at,
                deadline_at=c.deadline_at,
                timing_raw_text=c.timing_raw_text,
                location=c.location,
                mode=c.mode,
                eligibility_text=c.eligibility_text,
                branches_json=list(c.branches_json or []),
                years_json=list(c.years_json or []),
                semesters_json=list(c.semesters_json or []),
                tags_json=list(c.tags_json or []),
                visibility=payload.visibility,
                publication_status="published",
                published_at=now,
            )
            db.add(ann)
            db.flush()
        else:
            ann = existing
            if ann.publication_status != "published":
                ann.publication_status = "published"
                ann.published_at = now

        link = db.scalar(
            select(AnnouncementSource).where(
                AnnouncementSource.announcement_id == ann.id,
                AnnouncementSource.source_message_id == c.source_message_id,
            )
        )
        if link is None:
            db.add(
                AnnouncementSource(
                    announcement_id=ann.id,
                    source_message_id=c.source_message_id,
                    candidate_id=c.id,
                )
            )

        if payload.selected_media_ids is not None or payload.primary_media_id is not None:
            self._apply_candidate_media_selection(
                db,
                c,
                payload.selected_media_ids if payload.selected_media_ids is not None else [],
                payload.primary_media_id,
            )

        selected_cm_rows = db.execute(
            select(CandidateMedia)
            .where(
                CandidateMedia.candidate_id == c.id,
                CandidateMedia.is_selected.is_(True),
            )
            .order_by(CandidateMedia.is_primary.desc(), CandidateMedia.display_order.asc())
        ).scalars().all()
        for idx, cm in enumerate(selected_cm_rows):
            existing_am = db.scalar(
                select(AnnouncementMedia).where(
                    AnnouncementMedia.announcement_id == ann.id,
                    AnnouncementMedia.media_asset_id == cm.media_asset_id,
                )
            )
            if existing_am is None:
                db.add(
                    AnnouncementMedia(
                        announcement_id=ann.id,
                        media_asset_id=cm.media_asset_id,
                        is_primary=cm.is_primary,
                        display_order=idx,
                        moderation_status="approved",
                        approved_by_user_id=actor.id,
                    )
                )

        db.add(
            ModerationEvent(
                institution_id=actor.institution_id,
                announcement_id=ann.id,
                candidate_id=c.id,
                actor_user_id=actor.id,
                action="published",
                previous_status="pending",
                new_status="published",
                reason=payload.reason.strip() if payload.reason else None,
            )
        )
        db.add(
            AuditLog(
                institution_id=actor.institution_id,
                actor_user_id=actor.id,
                action="candidate_published",
                resource_type="announcement",
                resource_id=str(ann.id),
                metadata_json={
                    "candidate_id": str(c.id),
                    "visibility": payload.visibility,
                    "deduplicated": existing is not None,
                    "reason": payload.reason.strip() if payload.reason else None,
                },
            )
        )
        db.commit()
        db.refresh(ann)
        media_map = load_announcement_media_map(db, [ann.id])
        return _to_admin_announcement(ann, media_map.get(ann.id))

    def reject_candidate(
        self,
        db: Session,
        actor: User,
        candidate_id: uuid.UUID,
        reason: str | None,
    ) -> CandidateSummaryResponse:
        c = self._get_candidate(db, actor, candidate_id)
        if c.review_status != "pending":
            raise MotionError(
                f"Candidate is already '{c.review_status}'.",
                code="invalid_candidate_state",
                status_code=409,
            )
        c.review_status = "rejected"
        db.add(
            ModerationEvent(
                institution_id=actor.institution_id,
                candidate_id=c.id,
                actor_user_id=actor.id,
                action="rejected",
                previous_status="pending",
                new_status="rejected",
                reason=reason.strip() if reason else None,
            )
        )
        db.add(
            AuditLog(
                institution_id=actor.institution_id,
                actor_user_id=actor.id,
                action="candidate_rejected",
                resource_type="announcement_candidate",
                resource_id=str(c.id),
                metadata_json={"reason": reason.strip() if reason else None},
            )
        )
        db.commit()
        db.refresh(c)
        return _to_candidate_summary(c)

    def list_announcements(
        self,
        db: Session,
        actor: User,
        *,
        publication_status: str | None = None,
        category: str | None = None,
        visibility: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminAnnouncementListResponse:
        stmt = select(Announcement).where(Announcement.institution_id == actor.institution_id)
        if publication_status:
            stmt = stmt.where(Announcement.publication_status == publication_status)
        if category:
            stmt = stmt.where(Announcement.category == category)
        if visibility:
            stmt = stmt.where(Announcement.visibility == visibility)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(or_(Announcement.title.ilike(term), Announcement.organizer.ilike(term)))
        stmt = stmt.order_by(Announcement.created_at.desc())
        rows = list(db.scalars(stmt).all())
        page_rows, meta = _paginate(rows, page, page_size)
        media_map = load_announcement_media_map(db, [a.id for a in page_rows])
        return AdminAnnouncementListResponse(
            items=[_to_admin_announcement(a, media_map.get(a.id)) for a in page_rows],
            pagination=meta,
        )

    def get_announcement_media(
        self,
        db: Session,
        actor: User,
        announcement_id: uuid.UUID,
    ) -> AdminAnnouncementMediaResponse:
        ann = db.get(Announcement, announcement_id)
        if ann is None or ann.institution_id != actor.institution_id:
            raise NotFoundError("Announcement not found.")
        selected = load_announcement_media_map(db, [ann.id]).get(ann.id, [])
        selected_by_asset = {item.media_asset_id: item for item in selected}

        source_ids = list(
            db.scalars(
                select(AnnouncementSource.source_message_id).where(
                    AnnouncementSource.announcement_id == ann.id
                )
            ).all()
        )
        available: list[CandidateMediaItem] = []
        seen_assets: set[uuid.UUID] = set()
        if source_ids:
            sm_rows = db.execute(
                select(SourceMessageMedia, MediaAsset)
                .join(MediaAsset, SourceMessageMedia.media_asset_id == MediaAsset.id)
                .where(SourceMessageMedia.source_message_id.in_(source_ids))
                .order_by(SourceMessageMedia.display_order.asc(), SourceMessageMedia.created_at.asc())
            ).all()
            for idx, (sm, asset) in enumerate(sm_rows):
                if asset.id in seen_assets:
                    continue
                seen_assets.add(asset.id)
                sel = selected_by_asset.get(str(asset.id))
                available.append(
                    CandidateMediaItem(
                        media_asset_id=str(asset.id),
                        url=f"/api/v1/media/{asset.id}",
                        original_filename=sm.original_filename,
                        content_type=asset.content_type,
                        width=asset.width,
                        height=asset.height,
                        is_likely_non_content=asset.is_likely_non_content,
                        is_selected=sel is not None,
                        is_primary=sel.is_primary if sel is not None else False,
                        display_order=sel.display_order if sel is not None else idx,
                    )
                )
        return AdminAnnouncementMediaResponse(selected=selected, available=available)

    def update_announcement_media(
        self,
        db: Session,
        actor: User,
        announcement_id: uuid.UUID,
        payload: UpdateMediaSelectionRequest,
    ) -> AdminAnnouncementMediaResponse:
        ann = db.get(Announcement, announcement_id)
        if ann is None or ann.institution_id != actor.institution_id:
            raise NotFoundError("Announcement not found.")

        source_ids = list(
            db.scalars(
                select(AnnouncementSource.source_message_id).where(
                    AnnouncementSource.announcement_id == ann.id
                )
            ).all()
        )
        allowed_asset_ids: set[str] = set()
        if source_ids:
            for mid in db.scalars(
                select(SourceMessageMedia.media_asset_id).where(
                    SourceMessageMedia.source_message_id.in_(source_ids)
                )
            ).all():
                allowed_asset_ids.add(str(mid))
        existing_rows = db.execute(
            select(AnnouncementMedia).where(AnnouncementMedia.announcement_id == ann.id)
        ).scalars().all()
        for am in existing_rows:
            allowed_asset_ids.add(str(am.media_asset_id))

        ordered_selected = [mid for mid in payload.selected_media_ids if mid in allowed_asset_ids]
        primary_id = payload.primary_media_id if payload.primary_media_id in ordered_selected else None
        if primary_id is None and ordered_selected:
            primary_id = ordered_selected[0]

        existing_by_asset = {str(am.media_asset_id): am for am in existing_rows}
        selected_set = set(ordered_selected)
        for mid, am in existing_by_asset.items():
            if mid not in selected_set:
                db.delete(am)

        for idx, mid in enumerate(ordered_selected):
            am = existing_by_asset.get(mid)
            if am is None:
                db.add(
                    AnnouncementMedia(
                        announcement_id=ann.id,
                        media_asset_id=uuid.UUID(mid),
                        is_primary=(mid == primary_id),
                        display_order=idx,
                        moderation_status="approved",
                        approved_by_user_id=actor.id,
                    )
                )
            else:
                am.is_primary = mid == primary_id
                am.display_order = idx
                am.moderation_status = "approved"
                am.approved_by_user_id = actor.id

        db.add(
            AuditLog(
                institution_id=actor.institution_id,
                actor_user_id=actor.id,
                action="announcement_media_updated",
                resource_type="announcement",
                resource_id=str(ann.id),
                metadata_json={"selected_count": len(ordered_selected), "primary_media_id": primary_id},
            )
        )
        db.commit()
        return self.get_announcement_media(db, actor, announcement_id)

    def update_announcement(
        self,
        db: Session,
        actor: User,
        announcement_id: uuid.UUID,
        payload: AdminAnnouncementUpdateRequest,
    ) -> AdminAnnouncementResponse:
        ann = db.get(Announcement, announcement_id)
        if ann is None or ann.institution_id != actor.institution_id:
            raise NotFoundError("Announcement not found.")

        fields = payload.model_fields_set
        if "title" in fields and payload.title is not None:
            ann.title = payload.title.strip()
        if "description" in fields:
            ann.description = payload.description
        if "organizer" in fields:
            ann.organizer = payload.organizer.strip() if payload.organizer else None
        if "category" in fields and payload.category is not None:
            ann.category = payload.category
        if "subcategory" in fields:
            ann.subcategory = payload.subcategory
        if "registration_url" in fields:
            ann.registration_url = payload.registration_url
        if "start_at" in fields:
            ann.start_at = payload.start_at
        if "end_at" in fields:
            ann.end_at = payload.end_at
        if "deadline_at" in fields:
            ann.deadline_at = payload.deadline_at
        if "timing_raw_text" in fields:
            ann.timing_raw_text = payload.timing_raw_text
        if "location" in fields:
            ann.location = payload.location
        if "mode" in fields:
            ann.mode = payload.mode
        if "eligibility_text" in fields:
            ann.eligibility_text = payload.eligibility_text
        if "branches" in fields and payload.branches is not None:
            ann.branches_json = payload.branches
        if "years" in fields and payload.years is not None:
            ann.years_json = payload.years
        if "semesters" in fields and payload.semesters is not None:
            ann.semesters_json = payload.semesters
        if "tags" in fields and payload.tags is not None:
            ann.tags_json = payload.tags
        if "visibility" in fields and payload.visibility is not None:
            if payload.visibility in ("PUBLIC", "COHORT"):
                linked_cands = db.scalars(
                    select(AnnouncementCandidate)
                    .join(AnnouncementSource, AnnouncementSource.candidate_id == AnnouncementCandidate.id)
                    .where(AnnouncementSource.announcement_id == ann.id)
                ).all()
                for lc in linked_cands:
                    lc_flags = set(lc.privacy_flags_json or [])
                    if "personal_only" in lc_flags or "private_student_notice" in lc_flags:
                        raise MotionError(
                            "Announcements sourced from personal notices cannot be set to PUBLIC or COHORT visibility.",
                            code="privacy_policy_violation",
                            status_code=400,
                        )
            ann.visibility = payload.visibility

        db.add(
            ModerationEvent(
                institution_id=actor.institution_id,
                announcement_id=ann.id,
                actor_user_id=actor.id,
                action="announcement_edited",
                previous_status=ann.publication_status,
                new_status=ann.publication_status,
                reason=payload.reason.strip() if payload.reason else None,
            )
        )
        db.add(
            AuditLog(
                institution_id=actor.institution_id,
                actor_user_id=actor.id,
                action="announcement_edited",
                resource_type="announcement",
                resource_id=str(ann.id),
                metadata_json={"visibility": ann.visibility},
            )
        )
        db.commit()
        db.refresh(ann)
        media_map = load_announcement_media_map(db, [ann.id])
        return _to_admin_announcement(ann, media_map.get(ann.id))

    def unpublish_announcement(
        self,
        db: Session,
        actor: User,
        announcement_id: uuid.UUID,
        reason: str | None,
    ) -> AdminAnnouncementResponse:
        ann = db.get(Announcement, announcement_id)
        if ann is None or ann.institution_id != actor.institution_id:
            raise NotFoundError("Announcement not found.")
        prev_status = ann.publication_status
        ann.publication_status = "unpublished"
        db.add(
            ModerationEvent(
                institution_id=actor.institution_id,
                announcement_id=ann.id,
                actor_user_id=actor.id,
                action="unpublished",
                previous_status=prev_status,
                new_status="unpublished",
                reason=reason.strip() if reason else None,
            )
        )
        db.add(
            AuditLog(
                institution_id=actor.institution_id,
                actor_user_id=actor.id,
                action="announcement_unpublished",
                resource_type="announcement",
                resource_id=str(ann.id),
                metadata_json={
                    "previous_status": prev_status,
                    "new_status": "unpublished",
                    "reason": reason.strip() if reason else None,
                },
            )
        )
        db.commit()
        db.refresh(ann)
        media_map = load_announcement_media_map(db, [ann.id])
        return _to_admin_announcement(ann, media_map.get(ann.id))


admin_moderation_router = APIRouter(prefix="/admin", tags=["admin-moderation"])
_mod_service = AdminModerationService()


@admin_moderation_router.get("/candidates", response_model=CandidateListResponse)
def list_candidates(
    review_status: Literal["pending", "published", "rejected", "archived"] | None = Query(default="pending"),
    category: str | None = Query(default=None, max_length=64),
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> CandidateListResponse:
    return _mod_service.list_candidates(
        db, actor, review_status=review_status, category=category, q=q, page=page, page_size=page_size
    )


@admin_moderation_router.get("/candidates/{candidate_id}", response_model=CandidateDetailResponse)
def get_candidate(
    candidate_id: uuid.UUID,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> CandidateDetailResponse:
    return _mod_service.get_candidate(db, actor, candidate_id)


@admin_moderation_router.patch(
    "/candidates/{candidate_id}",
    response_model=CandidateSummaryResponse,
    dependencies=[Depends(require_csrf)],
)
def update_candidate(
    candidate_id: uuid.UUID,
    payload: CandidateUpdateRequest,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> CandidateSummaryResponse:
    return _mod_service.update_candidate(db, actor, candidate_id, payload)


@admin_moderation_router.post(
    "/candidates/{candidate_id}/publish",
    response_model=AdminAnnouncementResponse,
    dependencies=[Depends(require_csrf)],
)
def publish_candidate(
    candidate_id: uuid.UUID,
    payload: PublishCandidateRequest,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> AdminAnnouncementResponse:
    return _mod_service.publish_candidate(db, actor, candidate_id, payload)


@admin_moderation_router.post(
    "/candidates/{candidate_id}/reject",
    response_model=CandidateSummaryResponse,
    dependencies=[Depends(require_csrf)],
)
def reject_candidate(
    candidate_id: uuid.UUID,
    payload: RejectCandidateRequest | None = None,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> CandidateSummaryResponse:
    return _mod_service.reject_candidate(db, actor, candidate_id, payload.reason if payload else None)


@admin_moderation_router.get("/announcements", response_model=AdminAnnouncementListResponse)
def list_admin_announcements(
    publication_status: Literal["published", "unpublished", "archived", "draft"] | None = Query(default=None),
    category: str | None = Query(default=None, max_length=64),
    visibility: VisibilityOption | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> AdminAnnouncementListResponse:
    return _mod_service.list_announcements(
        db,
        actor,
        publication_status=publication_status,
        category=category,
        visibility=visibility,
        q=q,
        page=page,
        page_size=page_size,
    )


@admin_moderation_router.patch(
    "/announcements/{announcement_id}",
    response_model=AdminAnnouncementResponse,
    dependencies=[Depends(require_csrf)],
)
def update_admin_announcement(
    announcement_id: uuid.UUID,
    payload: AdminAnnouncementUpdateRequest,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> AdminAnnouncementResponse:
    return _mod_service.update_announcement(db, actor, announcement_id, payload)


@admin_moderation_router.post(
    "/announcements/{announcement_id}/unpublish",
    response_model=AdminAnnouncementResponse,
    dependencies=[Depends(require_csrf)],
)
def unpublish_admin_announcement(
    announcement_id: uuid.UUID,
    payload: RejectCandidateRequest | None = None,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> AdminAnnouncementResponse:
    return _mod_service.unpublish_announcement(db, actor, announcement_id, payload.reason if payload else None)


@admin_moderation_router.put(
    "/candidates/{candidate_id}/media",
    response_model=list[CandidateMediaItem],
    dependencies=[Depends(require_csrf)],
)
def update_candidate_media(
    candidate_id: uuid.UUID,
    payload: UpdateMediaSelectionRequest,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> list[CandidateMediaItem]:
    return _mod_service.update_candidate_media(db, actor, candidate_id, payload)


@admin_moderation_router.get(
    "/announcements/{announcement_id}/media",
    response_model=AdminAnnouncementMediaResponse,
)
def get_admin_announcement_media(
    announcement_id: uuid.UUID,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> AdminAnnouncementMediaResponse:
    return _mod_service.get_announcement_media(db, actor, announcement_id)


@admin_moderation_router.put(
    "/announcements/{announcement_id}/media",
    response_model=AdminAnnouncementMediaResponse,
    dependencies=[Depends(require_csrf)],
)
def update_admin_announcement_media(
    announcement_id: uuid.UUID,
    payload: UpdateMediaSelectionRequest,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> AdminAnnouncementMediaResponse:
    return _mod_service.update_announcement_media(db, actor, announcement_id, payload)


@admin_moderation_router.post(
    "/candidates/{candidate_id}/re-evaluate",
    response_model=CandidateDetailResponse,
    dependencies=[Depends(require_csrf)],
)
def re_evaluate_candidate(
    candidate_id: uuid.UUID,
    actor: User = Depends(require_roles("moderator", "admin")),
    db: Session = Depends(get_db),
) -> CandidateDetailResponse:
    return _mod_service.re_evaluate_candidate(db, actor, candidate_id)
