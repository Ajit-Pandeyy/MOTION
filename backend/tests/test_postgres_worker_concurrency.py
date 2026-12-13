import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import delete

from app.core.database import check_database_connection, get_session_factory
from app.modules.background_jobs.models import Job
from app.modules.background_jobs.queue import claim_next_job, complete_job, enqueue_job, fail_job


@pytest.mark.skipif(not check_database_connection(), reason="Local PostgreSQL not reachable in this test mode")
def test_postgres_skip_locked_concurrent_workers_and_retries() -> None:
    session_factory = get_session_factory()
    prefix = "pg-concurrency-test"

    with session_factory() as db:
        db.execute(delete(Job).where(Job.job_type == prefix))
        db.commit()

        j1 = enqueue_job(db, prefix, {"n": 1}, idempotency_key=f"{prefix}:1")
        j2 = enqueue_job(db, prefix, {"n": 2}, idempotency_key=f"{prefix}:2")
        expected_ids = {j1.id, j2.id}

    barrier = threading.Barrier(2)

    def worker_claim(worker_name: str):
        barrier.wait(timeout=5)
        with session_factory() as wdb:
            return claim_next_job(wdb, worker_id=worker_name)

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(worker_claim, "worker-a")
            f2 = pool.submit(worker_claim, "worker-b")
            c1 = f1.result(timeout=10)
            c2 = f2.result(timeout=10)

        assert c1 is not None and c2 is not None
        assert c1.id != c2.id
        assert {c1.id, c2.id} == expected_ids

        # Test exponential backoff retry & completion on real PostgreSQL
        with session_factory() as db:
            job1 = db.get(Job, c1.id)
            job2 = db.get(Job, c2.id)
            assert job1 is not None and job2 is not None
            fail_job(db, job1, "simulated transient error", base_backoff_seconds=15)
            db.refresh(job1)
            assert job1.status == "pending"
            assert job1.run_after > job1.created_at

            complete_job(db, job2)
            db.refresh(job2)
            assert job2.status == "completed"
    finally:
        with session_factory() as db:
            db.execute(delete(Job).where(Job.job_type == prefix))
            db.commit()
