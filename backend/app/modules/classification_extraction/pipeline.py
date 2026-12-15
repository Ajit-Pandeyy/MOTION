import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.modules.announcements_moderation.models import Announcement, AnnouncementSource
from app.modules.classification_extraction.llm_adapter import LLMAdapterProtocol
from app.modules.classification_extraction.models import AnnouncementCandidate, ExtractionRun
from app.modules.deduplication.service import (
    compute_candidate_fingerprint,
    find_existing_candidate_by_fingerprint,
    find_matching_announcement,
    has_processed_content_duplicate,
)
from app.modules.email_normalization.service import normalize_email
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.media.service import MediaService
from app.modules.sender_filtering.service import FilterPolicy, evaluate_message_relevance
from app.modules.users_institutions.models import Institution
from app.modules.validation_privacy.service import redact_pii, validate_and_apply_privacy


@dataclass(frozen=True)
class PipelineProcessResult:
    source_message_id: str
    status: str  # filtered_out | duplicate_skipped | extracted
    llm_invoked: bool
    candidates_created: int
    announcements_linked: int
    filter_reason: str | None = None


class IntelligencePipelineService:
    """Stages 2-9: Normalize -> Filter -> Deduplicate -> Extract -> Validate/Privacy -> Canonicalize."""

    def __init__(self, llm_adapter: LLMAdapterProtocol, allow_shared_moderation: bool = False) -> None:
        self._llm = llm_adapter
        self._allow_shared_moderation = allow_shared_moderation

    def process_source_message(self, db: Session, source_message_id: uuid.UUID) -> PipelineProcessResult:
        source = db.get(SourceMessage, source_message_id)
        if source is None:
            raise NotFoundError("Source message not found.")

        institution = db.get(Institution, source.institution_id)
        tz_name = institution.timezone if institution else "Asia/Kolkata"
        policy = FilterPolicy.from_institution_settings(institution.settings_json if institution else None)

        # Stage 2: Normalization (no LLM)
        normalized = normalize_email(source.raw_body_text, source.subject)
        source.normalized_text = normalized.normalized_text
        source.extracted_urls_json = normalized.extracted_urls
        source.content_fingerprint = normalized.content_fingerprint
        db.flush()

        # Stage 3: Data-driven filtering (no LLM)
        decision = evaluate_message_relevance(
            sender_email=source.sender_email,
            subject=source.subject,
            normalized_text=normalized.normalized_text,
            policy=policy,
        )
        if not decision.is_relevant:
            db.commit()
            return PipelineProcessResult(
                source_message_id=str(source.id),
                status="filtered_out",
                llm_invoked=False,
                candidates_created=0,
                announcements_linked=0,
                filter_reason=decision.reason,
            )

        # Stage 4: Exact content duplicate check before any LLM call (institution-scoped)
        existing_dup = has_processed_content_duplicate(
            db=db,
            owner_user_id=source.owner_user_id,
            content_fingerprint=normalized.content_fingerprint,
            exclude_source_id=source.id,
            institution_id=source.institution_id,
        )
        if existing_dup is not None:
            db.commit()
            return PipelineProcessResult(
                source_message_id=str(source.id),
                status="duplicate_skipped",
                llm_invoked=False,
                candidates_created=0,
                announcements_linked=0,
            )

        # Idempotency guard: if this source already has an extraction run, skip re-extraction
        existing_run = db.scalar(select(ExtractionRun).where(ExtractionRun.source_message_id == source.id))
        if existing_run is not None:
            return PipelineProcessResult(
                source_message_id=str(source.id),
                status="duplicate_skipped",
                llm_invoked=False,
                candidates_created=0,
                announcements_linked=0,
            )

        # Stage 8a: Redact PII before eligible text reaches an LLM adapter
        redacted_text, pii_flags = redact_pii(normalized.normalized_text)

        # Stage 5 & 6: Selective Classification & Multi-Announcement Extraction
        adapter_res = self._llm.extract(
            subject=source.subject,
            redacted_text=redacted_text,
            sender_name=source.sender_name,
            urls=normalized.extracted_urls,
            institution_timezone=tz_name,
        )

        run = ExtractionRun(
            source_message_id=source.id,
            pipeline_version="phase3-v1",
            provider=adapter_res.provider,
            model_name=adapter_res.model_name,
            status="completed",
            token_input_count=adapter_res.token_input_count,
            token_output_count=adapter_res.token_output_count,
            estimated_cost_usd=adapter_res.estimated_cost_usd,
        )
        db.add(run)
        db.flush()

        candidates_created = 0
        announcements_linked = 0

        effective_allow_shared = self._allow_shared_moderation or (
            source.ingestion_source_type == "manual_import"
        )
        for raw_item in adapter_res.output.announcements:
            # Stage 7 & 8b: Validation & Privacy Rules
            validated = validate_and_apply_privacy(
                item=raw_item,
                source_subject=source.subject,
                pii_flags=pii_flags,
                allow_shared_moderation=effective_allow_shared,
            )
            item = validated.item
            cand_fp = compute_candidate_fingerprint(
                title=item.title,
                organizer=item.organizer,
                registration_url=item.registration_url,
                deadline_at=item.deadline_at,
            )

            existing_cand = find_existing_candidate_by_fingerprint(db, source.institution_id, cand_fp)
            if existing_cand is None:
                candidate = AnnouncementCandidate(
                    institution_id=source.institution_id,
                    owner_user_id=source.owner_user_id,
                    source_message_id=source.id,
                    extraction_run_id=run.id,
                    title=item.title,
                    description=item.description,
                    organizer=item.organizer,
                    category=item.category,
                    subcategory=item.subcategory,
                    registration_url=item.registration_url,
                    start_at=item.start_at,
                    end_at=item.end_at,
                    deadline_at=item.deadline_at,
                    timing_raw_text=item.timing_raw_text,
                    location=item.location,
                    mode=item.mode,
                    eligibility_text=item.eligibility_text,
                    branches_json=item.branches,
                    years_json=item.years,
                    semesters_json=item.semesters,
                    tags_json=item.tags,
                    confidence=item.confidence,
                    candidate_fingerprint=cand_fp,
                    privacy_flags_json=validated.privacy_flags,
                    review_status=validated.review_status,
                )
                db.add(candidate)
                db.flush()
                candidates_created += 1
            else:
                candidate = existing_cand

            # Manual imports always wait for human moderation before creating canonical Announcements
            if source.ingestion_source_type == "manual_import":
                continue

            # Stage 9: Canonicalize into PERSONAL announcement (owner-scoped) & link provenance
            announcement = find_matching_announcement(
                db=db,
                institution_id=source.institution_id,
                canonical_fingerprint=cand_fp,
                registration_url=item.registration_url,
                title=item.title,
            )
            if announcement is None:
                announcement = Announcement(
                    institution_id=source.institution_id,
                    owner_user_id=source.owner_user_id,
                    canonical_fingerprint=cand_fp,
                    title=item.title,
                    description=item.description,
                    organizer=item.organizer,
                    category=item.category,
                    subcategory=item.subcategory,
                    registration_url=item.registration_url,
                    start_at=item.start_at,
                    end_at=item.end_at,
                    deadline_at=item.deadline_at,
                    timing_raw_text=item.timing_raw_text,
                    location=item.location,
                    mode=item.mode,
                    eligibility_text=item.eligibility_text,
                    branches_json=item.branches,
                    years_json=item.years,
                    semesters_json=item.semesters,
                    tags_json=item.tags,
                    visibility="PERSONAL",
                    publication_status="published" if validated.review_status == "private_only" else "pending_review",
                    published_at=datetime.now(UTC) if validated.review_status == "private_only" else None,
                )
                db.add(announcement)
                db.flush()

            existing_link = db.scalar(
                select(AnnouncementSource).where(
                    AnnouncementSource.announcement_id == announcement.id,
                    AnnouncementSource.source_message_id == source.id,
                )
            )
            if existing_link is None:
                db.add(
                    AnnouncementSource(
                        announcement_id=announcement.id,
                        source_message_id=source.id,
                        candidate_id=candidate.id,
                    )
                )
                announcements_linked += 1

        MediaService(get_settings()).attach_source_media_to_candidates(db, source.id)
        db.commit()
        return PipelineProcessResult(
            source_message_id=str(source.id),
            status="extracted",
            llm_invoked=adapter_res.provider != "deterministic",
            candidates_created=candidates_created,
            announcements_linked=announcements_linked,
        )
