from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.background_jobs.models import Job


def enqueue_job(
    db: Session,
    job_type: str,
    payload: dict,
    idempotency_key: str | None = None,
    max_attempts: int = 5,
) -> Job:
    """Enqueue a background job idempotently."""
    if idempotency_key:
        existing = db.scalar(select(Job).where(Job.idempotency_key == idempotency_key))
        if existing is not None:
            return existing

    job = Job(
        job_type=job_type,
        payload_json=payload,
        status="pending",
        attempts=0,
        max_attempts=max_attempts,
        run_after=datetime.now(UTC),
        idempotency_key=idempotency_key,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def claim_next_job(db: Session, worker_id: str) -> Job | None:
    """Safely claim the next eligible pending job using FOR UPDATE SKIP LOCKED."""
    now = datetime.now(UTC)
    stmt = (
        select(Job)
        .where(Job.status == "pending", Job.run_after <= now)
        .order_by(Job.run_after.asc(), Job.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = db.scalar(stmt)
    if job is None:
        return None

    job.status = "running"
    job.attempts += 1
    job.locked_at = now
    job.locked_by = worker_id
    db.commit()
    db.refresh(job)
    return job


def complete_job(db: Session, job: Job) -> None:
    job.status = "completed"
    job.locked_at = None
    job.locked_by = None
    job.last_error = None
    db.commit()


def fail_job(db: Session, job: Job, error_message: str, base_backoff_seconds: int = 30) -> None:
    """Mark job failed; schedule exponential backoff retry or move to dead-letter status."""
    job.locked_at = None
    job.locked_by = None
    job.last_error = error_message[:2000]
    if job.attempts >= job.max_attempts:
        job.status = "dead"
    else:
        delay = base_backoff_seconds * (2 ** max(0, job.attempts - 1))
        job.status = "pending"
        job.run_after = datetime.now(UTC) + timedelta(seconds=delay)
    db.commit()
