import hashlib
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import MotionError, NotFoundError
from app.modules.background_jobs.models import AuditLog, Job
from app.modules.background_jobs.queue import enqueue_job
from app.modules.classification_extraction.models import AnnouncementCandidate, ExtractionRun
from app.modules.ingestion_sync.email_parser import parse_email_upload, sanitize_filename
from app.modules.ingestion_sync.models import ImportBatch, SourceMessage
from app.modules.media.service import MediaService, RawImageAttachment
from app.modules.users_institutions.models import User


class ManualImportService:
    """Admin-only batch ingestion of .eml and .msg files into the existing intelligence pipeline."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def ingest_batch(
        self,
        db: Session,
        admin: User,
        files: list[tuple[str, bytes]],
    ) -> ImportBatch:
        if not files:
            raise MotionError("Select at least one .eml or .msg file to import.", code="empty_import", status_code=422)
        if len(files) > self._settings.import_max_files_per_batch:
            raise MotionError(
                f"Maximum {self._settings.import_max_files_per_batch} files allowed per batch.",
                code="batch_file_limit_exceeded",
                status_code=413,
            )

        total_bytes = sum(len(data) for _, data in files)
        if total_bytes > self._settings.import_max_batch_bytes:
            raise MotionError(
                "Total batch size exceeds the configured limit.",
                code="batch_size_limit_exceeded",
                status_code=413,
            )

        now = datetime.now(UTC)
        retention_at = now + timedelta(days=self._settings.source_retention_days)
        batch = ImportBatch(
            institution_id=admin.institution_id,
            uploaded_by_user_id=admin.id,
            source_type="manual_import",
            status="queued",
            submitted_count=len(files),
        )
        db.add(batch)
        db.flush()

        file_results: list[dict] = []
        accepted = 0
        duplicates = 0
        failed = 0
        seen_batch_hashes: set[str] = set()

        for raw_name, raw_bytes in files:
            safe_name = sanitize_filename(raw_name)
            if len(raw_bytes) == 0:
                failed += 1
                file_results.append({"filename": safe_name, "status": "failed", "detail": "File is empty."})
                continue
            if len(raw_bytes) > self._settings.import_max_file_bytes:
                failed += 1
                file_results.append(
                    {"filename": safe_name, "status": "failed", "detail": "File exceeds maximum size limit."}
                )
                continue

            file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
            if file_sha256 in seen_batch_hashes:
                duplicates += 1
                file_results.append(
                    {"filename": safe_name, "status": "duplicate", "detail": "Duplicate file in the same batch."}
                )
                continue

            existing_sha = db.scalar(
                select(SourceMessage).where(
                    SourceMessage.institution_id == admin.institution_id,
                    SourceMessage.source_file_sha256 == file_sha256,
                )
            )
            if existing_sha is not None:
                duplicates += 1
                file_results.append(
                    {"filename": safe_name, "status": "duplicate", "detail": "File already imported previously."}
                )
                continue

            try:
                parsed = parse_email_upload(safe_name, raw_bytes)
            except Exception as exc:
                failed += 1
                file_results.append({"filename": safe_name, "status": "failed", "detail": str(exc)})
                continue

            seen_batch_hashes.add(file_sha256)
            src = SourceMessage(
                institution_id=admin.institution_id,
                owner_user_id=admin.id,
                mail_connection_id=None,
                ingestion_source_type="manual_import",
                import_batch_id=batch.id,
                source_file_sha256=file_sha256,
                original_filename=parsed.filename,
                external_message_id=f"manual:{file_sha256}",
                internet_message_id=parsed.internet_message_id,
                sender_email=parsed.sender_email,
                sender_name=parsed.sender_name,
                subject=parsed.subject,
                received_at=parsed.received_at,
                raw_body_text=parsed.body_text,
                extracted_urls_json=[],
                retention_expires_at=retention_at,
            )
            db.add(src)
            db.flush()

            if parsed.images:
                try:
                    MediaService(self._settings).ingest_source_media(
                        db,
                        src,
                        [
                            RawImageAttachment(
                                filename=img.filename,
                                content_type=img.content_type,
                                content_id=img.content_id,
                                data=img.data,
                            )
                            for img in parsed.images
                        ],
                        ingestion_source_type="manual_import",
                    )
                except Exception:
                    pass

            enqueue_job(
                db,
                job_type="process_source_message",
                payload={"source_message_id": str(src.id)},
                idempotency_key=f"process_source:{src.id}",
            )
            accepted += 1
            file_results.append(
                {
                    "filename": parsed.filename,
                    "status": "queued",
                    "source_message_id": str(src.id),
                }
            )

        batch.accepted_count = accepted
        batch.duplicate_count = duplicates
        batch.failed_count = failed
        batch.file_results_json = file_results
        if accepted == 0:
            batch.status = "failed" if failed == len(files) else "completed"
            batch.completed_at = now

        db.add(
            AuditLog(
                institution_id=admin.institution_id,
                actor_user_id=admin.id,
                action="manual_import_batch_created",
                resource_type="import_batch",
                resource_id=str(batch.id),
                metadata_json={
                    "submitted": len(files),
                    "accepted": accepted,
                    "duplicates": duplicates,
                    "failed": failed,
                },
            )
        )
        db.commit()
        db.refresh(batch)
        return batch

    def reconcile_batch(self, db: Session, batch_id: uuid.UUID) -> ImportBatch | None:
        batch = db.get(ImportBatch, batch_id)
        if batch is None:
            return None

        sources = list(db.scalars(select(SourceMessage).where(SourceMessage.import_batch_id == batch.id)).all())
        if not sources:
            return batch

        source_ids = [s.id for s in sources]
        jobs = list(
            db.scalars(
                select(Job).where(
                    Job.job_type == "process_source_message",
                    Job.idempotency_key.in_([f"process_source:{sid}" for sid in source_ids]),
                )
            ).all()
        )
        jobs_by_src = {j.payload_json.get("source_message_id"): j for j in jobs}

        runs_by_src = {
            r.source_message_id: r
            for r in db.scalars(select(ExtractionRun).where(ExtractionRun.source_message_id.in_(source_ids))).all()
        }
        cands_count = len(
            db.scalars(
                select(AnnouncementCandidate).where(AnnouncementCandidate.source_message_id.in_(source_ids))
            ).all()
        )

        # Count ingestion-stage failures + duplicates (entries without source_message_id)
        ingest_dups = sum(
            1
            for r in (batch.file_results_json or [])
            if not r.get("source_message_id") and r.get("status") == "duplicate"
        )
        ingest_fails = sum(
            1
            for r in (batch.file_results_json or [])
            if not r.get("source_message_id") and r.get("status") == "failed"
        )

        processed = 0
        filtered = 0
        content_dups = 0
        job_fails = 0
        pending_or_running = 0

        per_src_status: dict[str, str] = {}
        for s in sources:
            job = jobs_by_src.get(str(s.id))
            if job is None:
                continue
            if job.status in ("pending", "running"):
                pending_or_running += 1
                per_src_status[str(s.id)] = "queued"
            elif job.status == "failed":
                job_fails += 1
                per_src_status[str(s.id)] = "failed"
            elif job.status == "completed":
                processed += 1
                if s.id not in runs_by_src:
                    if s.content_fingerprint:
                        earlier = db.scalar(
                            select(SourceMessage).where(
                                SourceMessage.institution_id == s.institution_id,
                                SourceMessage.content_fingerprint == s.content_fingerprint,
                                SourceMessage.id != s.id,
                            )
                        )
                        if earlier is not None:
                            content_dups += 1
                            per_src_status[str(s.id)] = "duplicate"
                        else:
                            filtered += 1
                            per_src_status[str(s.id)] = "filtered"
                    else:
                        filtered += 1
                        per_src_status[str(s.id)] = "filtered"
                else:
                    per_src_status[str(s.id)] = "extracted"

        updated_results = []
        for entry in batch.file_results_json or []:
            sid = entry.get("source_message_id")
            if sid and sid in per_src_status:
                updated_results.append({**entry, "status": per_src_status[sid]})
            else:
                updated_results.append(entry)
        batch.file_results_json = updated_results

        batch.processed_count = processed
        batch.filtered_count = filtered
        batch.duplicate_count = ingest_dups + content_dups
        batch.failed_count = ingest_fails + job_fails
        batch.candidates_created_count = cands_count

        if pending_or_running > 0:
            batch.status = "processing"
            batch.completed_at = None
        else:
            if batch.failed_count > 0 and processed == 0:
                batch.status = "failed"
            elif batch.failed_count > 0:
                batch.status = "completed_with_errors"
            else:
                batch.status = "completed"
            batch.completed_at = batch.completed_at or datetime.now(UTC)

        db.commit()
        db.refresh(batch)
        return batch

    def retry_failed_items(self, db: Session, admin: User, batch_id: uuid.UUID) -> ImportBatch:
        batch = db.get(ImportBatch, batch_id)
        if batch is None or batch.institution_id != admin.institution_id:
            raise NotFoundError("Import batch not found.")

        sources = list(db.scalars(select(SourceMessage).where(SourceMessage.import_batch_id == batch.id)).all())
        retried = 0
        now = datetime.now(UTC)
        for s in sources:
            job = db.scalar(select(Job).where(Job.idempotency_key == f"process_source:{s.id}"))
            if job is not None and job.status == "failed":
                job.status = "pending"
                job.attempts = 0
                job.run_after = now
                job.last_error = None
                job.locked_at = None
                job.locked_by = None
                retried += 1

        if retried > 0:
            batch.status = "queued"
            batch.completed_at = None

        db.add(
            AuditLog(
                institution_id=admin.institution_id,
                actor_user_id=admin.id,
                action="manual_import_batch_retried",
                resource_type="import_batch",
                resource_id=str(batch.id),
                metadata_json={"jobs_retried": retried},
            )
        )
        db.commit()
        return self.reconcile_batch(db, batch.id) or batch

    def list_batches(self, db: Session, admin: User, limit: int = 25) -> list[ImportBatch]:
        return list(
            db.scalars(
                select(ImportBatch)
                .where(ImportBatch.institution_id == admin.institution_id)
                .order_by(ImportBatch.created_at.desc())
                .limit(limit)
            ).all()
        )

    def get_batch(self, db: Session, admin: User, batch_id: uuid.UUID) -> ImportBatch:
        batch = db.get(ImportBatch, batch_id)
        if batch is None or batch.institution_id != admin.institution_id:
            raise NotFoundError("Import batch not found.")
        return self.reconcile_batch(db, batch.id) or batch
