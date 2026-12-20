import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import MotionError
from app.modules.announcements_moderation.models import AnnouncementSource
from app.modules.background_jobs.models import AuditLog
from app.modules.classification_extraction.models import AnnouncementCandidate, ExtractionRun
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.media.models import AnnouncementMedia, CandidateMedia, MediaAsset, SourceMessageMedia
from app.modules.media.storage import LocalMediaStorage


@dataclass(frozen=True)
class RetentionCleanupResult:
    dry_run: bool
    retention_days: int
    expired_messages_scrubbed: int
    expired_messages_deleted: int
    unreferenced_media_deleted: int
    media_bytes_freed: int


class RetentionService:
    """Enforces raw source-message retention and safe unreferenced media cleanup."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def run_cleanup(
        self,
        db: Session,
        *,
        institution_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        retention_days: int | None = None,
        dry_run: bool = True,
        now: datetime | None = None,
    ) -> RetentionCleanupResult:
        effective_days = self._settings.source_retention_days if retention_days is None else retention_days
        if effective_days < 1 or effective_days > 3650:
            raise MotionError(
                "retention_days must be between 1 and 3650.",
                code="invalid_retention_days",
                status_code=422,
            )

        current_time = now or datetime.now(UTC)
        if retention_days is None:
            expiry_filter = (
                SourceMessage.retention_expires_at.is_not(None)
                & (SourceMessage.retention_expires_at <= current_time)
            )
        else:
            cutoff = current_time - timedelta(days=effective_days)
            expiry_filter = SourceMessage.created_at <= cutoff

        expired_messages = db.scalars(
            select(SourceMessage).where(
                SourceMessage.institution_id == institution_id,
                expiry_filter,
            )
        ).all()

        to_scrub: list[SourceMessage] = []
        to_delete: list[SourceMessage] = []

        for msg in expired_messages:
            has_provenance = (
                db.scalar(
                    select(AnnouncementSource.id).where(AnnouncementSource.source_message_id == msg.id).limit(1)
                )
                is not None
                or db.scalar(
                    select(AnnouncementCandidate.id).where(AnnouncementCandidate.source_message_id == msg.id).limit(1)
                )
                is not None
                or db.scalar(
                    select(ExtractionRun.id).where(ExtractionRun.source_message_id == msg.id).limit(1)
                )
                is not None
            )

            if has_provenance:
                already_scrubbed = (
                    msg.raw_body_text is None
                    and msg.normalized_text is None
                    and not msg.extracted_urls_json
                    and msg.sender_name is None
                    and msg.original_filename is None
                )
                if not already_scrubbed:
                    to_scrub.append(msg)
            else:
                to_delete.append(msg)

        scrubbed_ids = [m.id for m in to_scrub]
        deleted_ids = [m.id for m in to_delete]

        # Identify media links on expired/scrubbed messages that are NOT used by any candidate or announcement
        protected_media_subq = (
            select(AnnouncementMedia.media_asset_id)
            .union(select(CandidateMedia.media_asset_id))
            .scalar_subquery()
        )

        # In dry-run, also simulate removal of SourceMessageMedia rows belonging to to_scrub / to_delete
        simulated_removed_msg_ids = set(scrubbed_ids) | set(deleted_ids)

        if not dry_run:
            for msg in to_scrub:
                msg.raw_body_text = None
                msg.normalized_text = None
                msg.extracted_urls_json = []
                msg.sender_name = None
                msg.original_filename = None

            if scrubbed_ids:
                db.execute(
                    delete(SourceMessageMedia).where(
                        SourceMessageMedia.source_message_id.in_(scrubbed_ids),
                        SourceMessageMedia.media_asset_id.not_in(protected_media_subq),
                    )
                )

            if deleted_ids:
                db.execute(
                    delete(SourceMessageMedia).where(
                        SourceMessageMedia.source_message_id.in_(deleted_ids)
                    )
                )
                db.execute(delete(SourceMessage).where(SourceMessage.id.in_(deleted_ids)))

            db.flush()

        # Find unreferenced MediaAssets in this institution
        all_inst_assets = db.scalars(
            select(MediaAsset).where(MediaAsset.institution_id == institution_id)
        ).all()

        ann_media_ids = set(db.scalars(select(AnnouncementMedia.media_asset_id)).all())
        cand_media_ids = set(db.scalars(select(CandidateMedia.media_asset_id)).all())

        if dry_run:
            remaining_src_media_ids = set(
                db.scalars(
                    select(SourceMessageMedia.media_asset_id).where(
                        or_(
                            SourceMessageMedia.source_message_id.not_in(simulated_removed_msg_ids)
                            if simulated_removed_msg_ids
                            else True,
                        )
                    )
                ).all()
            )
        else:
            remaining_src_media_ids = set(db.scalars(select(SourceMessageMedia.media_asset_id)).all())

        orphan_assets = [
            asset
            for asset in all_inst_assets
            if asset.id not in ann_media_ids
            and asset.id not in cand_media_ids
            and asset.id not in remaining_src_media_ids
        ]

        bytes_freed = sum(asset.file_size for asset in orphan_assets)

        if not dry_run:
            storage = LocalMediaStorage(self._settings.media_storage_dir)
            for asset in orphan_assets:
                storage.delete(asset.storage_key)
                db.delete(asset)

            db.add(
                AuditLog(
                    institution_id=institution_id,
                    actor_user_id=actor_user_id,
                    action="retention_cleanup_executed",
                    resource_type="source_message",
                    resource_id=str(institution_id),
                    metadata_json={
                        "retention_days": effective_days,
                        "expired_messages_scrubbed": len(to_scrub),
                        "expired_messages_deleted": len(to_delete),
                        "unreferenced_media_deleted": len(orphan_assets),
                        "media_bytes_freed": bytes_freed,
                    },
                )
            )
            db.commit()

        return RetentionCleanupResult(
            dry_run=dry_run,
            retention_days=effective_days,
            expired_messages_scrubbed=len(to_scrub),
            expired_messages_deleted=len(to_delete),
            unreferenced_media_deleted=len(orphan_assets),
            media_bytes_freed=bytes_freed,
        )
