"""Background worker entrypoint (PostgreSQL jobs queue)."""

import logging
import socket
import time
import uuid

from app.core.config import get_settings, validate_production_settings
from app.core.database import get_session_factory
from app.core.logging import configure_logging
from app.modules.background_jobs.queue import claim_next_job, complete_job, fail_job
from app.modules.bookmarks_personalization import models as _bm_models  # noqa: F401
from app.modules.classification_extraction.llm_adapter import get_llm_adapter
from app.modules.classification_extraction.pipeline import IntelligencePipelineService
from app.modules.ingestion_sync.manual_import_service import ManualImportService
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.mail_connections import models as _mc_models  # noqa: F401
from app.modules.media import models as _media_models  # noqa: F401

logger = logging.getLogger("motion.worker")


def process_one_job(worker_id: str) -> bool:
    settings = get_settings()
    session_factory = get_session_factory()
    with session_factory() as db:
        job = claim_next_job(db, worker_id=worker_id)
        if job is None:
            return False

        job_id = str(job.id)
        try:
            source_id = None
            if job.job_type == "process_source_message":
                source_id = uuid.UUID(job.payload_json["source_message_id"])
                pipeline = IntelligencePipelineService(llm_adapter=get_llm_adapter(settings))
                pipeline.process_source_message(db=db, source_message_id=source_id)
            else:
                raise ValueError(f"Unsupported job_type: {job.job_type}")
            complete_job(db, job)
        except Exception as exc:
            db.rollback()
            logger.exception("Job failed", extra={"job_id": job_id})
            fail_job(db, job, str(exc))

        if source_id is not None:
            src = db.get(SourceMessage, source_id)
            if src is not None and src.import_batch_id is not None:
                ManualImportService(settings).reconcile_batch(db, src.import_batch_id)
        return True


def run_worker_loop(poll_interval_seconds: int = 5) -> None:
    settings = get_settings()
    validate_production_settings(settings)
    configure_logging(settings.log_level)
    worker_id = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
    logger.info("MOTION background worker started", extra={"worker_id": worker_id})
    while True:
        worked = process_one_job(worker_id=worker_id)
        if not worked:
            time.sleep(poll_interval_seconds)


if __name__ == "__main__":
    run_worker_loop()
