from collections.abc import Generator
from email.message import EmailMessage

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.cli import provision_admin
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import get_rate_limiter
from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, sign_payload
from app.main import app
from app.modules.background_jobs.models import Job
from app.modules.classification_extraction.llm_adapter import MockLLMAdapter
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.classification_extraction.pipeline import IntelligencePipelineService
from app.modules.ingestion_sync.manual_import_service import ManualImportService
from app.modules.ingestion_sync.models import ImportBatch, SourceMessage
from app.modules.users_institutions.models import Institution, User


def _build_eml(subject: str, sender: str, body: str, html: str | None = None) -> bytes:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = "students@abes.ac.in"
    msg["Date"] = "Mon, 14 Dec 2026 10:00:00 +0530"
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype="html")
    msg.add_attachment(b"MZ_UNSAFE_BINARY", maintype="application", subtype="octet-stream", filename="payload.exe")
    return msg.as_bytes()


@pytest.fixture
def ingest_env() -> Generator[tuple[TestClient, sessionmaker, Settings, dict[str, str]], None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    settings = Settings(
        app_env="test",
        app_debug=True,
        secret_key="test-secret-key-phase454",
        csrf_secret="test-csrf-secret-phase454",
        import_max_files_per_batch=4,
        import_max_file_bytes=200_000,
        microsoft_client_id="",
        microsoft_client_secret="",
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides.clear()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    get_rate_limiter().clear()

    with TestingSessionLocal() as db:
        admin = provision_admin(
            db,
            settings,
            email="admin@abes.ac.in",
            full_name="ABES Admin",
            institution_slug="abes",
            password="admin passphrase very secure",
        )
        abes = db.scalar(select(Institution).where(Institution.slug == "abes"))
        assert abes is not None

        student = User(
            institution_id=abes.id,
            email="student@abes.ac.in",
            display_name="Student",
            role="student",
            account_status="approved",
            is_active=True,
        )
        other_inst = Institution(
            name="Other", slug="other", domain="other.edu", timezone="Asia/Kolkata", settings_json={}
        )
        db.add_all([student, other_inst])
        db.flush()
        other_admin = User(
            institution_id=other_inst.id,
            email="admin@other.edu",
            display_name="Other Admin",
            role="admin",
            account_status="approved",
            is_active=True,
        )
        db.add(other_admin)
        db.commit()

        ctx = {
            "admin_id": str(admin.id),
            "student_id": str(student.id),
            "inst_id": str(abes.id),
            "other_admin_id": str(other_admin.id),
            "other_inst_id": str(other_inst.id),
        }

    client = TestClient(app)
    yield client, TestingSessionLocal, settings, ctx
    app.dependency_overrides.clear()
    get_rate_limiter().clear()


def _as(client: TestClient, settings: Settings, user_id: str, inst_id: str) -> dict[str, str]:
    client.cookies.clear()
    cookie = sign_payload({"user_id": user_id, "institution_id": inst_id, "session_version": 1}, settings.secret_key)
    client.cookies.set(SESSION_COOKIE_NAME, cookie)
    client.cookies.set(CSRF_COOKIE_NAME, "csrf-454")
    return {"X-CSRF-Token": "csrf-454"}


def test_import_authorization_limits_malformed_and_graph_status(ingest_env) -> None:
    client, _, settings, ctx = ingest_env

    # Unauthenticated & student rejected
    assert client.get("/api/v1/admin/imports").status_code == 401
    stu_hdr = _as(client, settings, ctx["student_id"], ctx["inst_id"])
    assert client.get("/api/v1/admin/imports").status_code == 403
    assert client.get("/api/v1/mail-connections/status").status_code == 403
    assert (
        client.post(
            "/api/v1/admin/imports",
            headers=stu_hdr,
            files=[("files", ("a.eml", b"hello", "message/rfc822"))],
        ).status_code
        == 403
    )

    adm_hdr = _as(client, settings, ctx["admin_id"], ctx["inst_id"])
    st = client.get("/api/v1/mail-connections/status").json()
    assert st["configured"] is False
    assert st["has_connection"] is False

    # Exceeding file count limit -> 413
    too_many = [("files", (f"m{i}.eml", b"Subject: x\n\nhi", "message/rfc822")) for i in range(5)]
    assert client.post("/api/v1/admin/imports", headers=adm_hdr, files=too_many).status_code == 413

    # Unsupported (.zip), empty, and fake .msg handled gracefully per-file
    bad_batch = client.post(
        "/api/v1/admin/imports",
        headers=adm_hdr,
        files=[
            ("files", ("archive.zip", b"PK\x03\x04...", "application/zip")),
            ("files", ("empty.eml", b"", "message/rfc822")),
            ("files", ("fake.msg", b"not-ole2-header", "application/octet-stream")),
        ],
    )
    assert bad_batch.status_code == 202
    data = bad_batch.json()
    assert data["failed_count"] == 3
    assert data["accepted_count"] == 0
    assert data["status"] == "failed"

    # Cross-institution admin cannot view batch
    _as(client, settings, ctx["other_admin_id"], ctx["other_inst_id"])
    assert client.get(f"/api/v1/admin/imports/{data['id']}").status_code == 404


def test_eml_import_dedup_worker_retry_and_personal_privacy_guard(ingest_env) -> None:
    client, session_factory, settings, ctx = ingest_env
    adm_hdr = _as(client, settings, ctx["admin_id"], ctx["inst_id"])

    eml_hack = _build_eml(
        subject="Synthetic Winter Hackathon 2027",
        sender="Coding Club <events@abes.ac.in>",
        body="Join our 36-hour hackathon. Register at https://events.demo.college.edu/hack",
        html="<script>alert(1)</script><p>Join our 36-hour hackathon.</p>",
    )
    eml_irrelevant = _build_eml(
        subject="Lunch Menu Update",
        sender="random@gmail.com",
        body="Just checking in for coffee today.",
    )

    resp = client.post(
        "/api/v1/admin/imports",
        headers=adm_hdr,
        files=[
            ("files", ("hack.eml", eml_hack, "message/rfc822")),
            ("files", ("hack_copy.eml", eml_hack, "message/rfc822")),  # exact sha256 dup in same batch
            ("files", ("irrelevant.eml", eml_irrelevant, "message/rfc822")),
        ],
    )
    assert resp.status_code == 202
    batch_data = resp.json()
    assert batch_data["submitted_count"] == 3
    assert batch_data["accepted_count"] == 2
    assert batch_data["duplicate_count"] == 1

    # Process queued jobs through existing pipeline (MockLLMAdapter)
    with session_factory() as db:
        jobs = db.scalars(select(Job).where(Job.status == "pending")).all()
        assert len(jobs) == 2
        pipeline = IntelligencePipelineService(llm_adapter=MockLLMAdapter())
        svc = ManualImportService(settings)
        for job in jobs:
            src_id = job.payload_json["source_message_id"]
            import uuid

            pipeline.process_source_message(db, uuid.UUID(src_id))
            job.status = "completed"
            db.commit()
        batch_obj = db.get(ImportBatch, uuid.UUID(batch_data["id"]))
        assert batch_obj is not None
        svc.reconcile_batch(db, batch_obj.id)

        # Verify attachment binary was NOT saved and script tags are stripped in normalized_text
        srcs = db.scalars(select(SourceMessage)).all()
        assert all("MZ_UNSAFE_BINARY" not in (s.raw_body_text or "") for s in srcs)
        assert all("<script>" not in (s.normalized_text or "") for s in srcs)

    # Batch details reflect reconciled counts
    refreshed = client.get(f"/api/v1/admin/imports/{batch_data['id']}").json()
    assert refreshed["status"] == "completed"
    assert refreshed["processed_count"] == 2
    assert refreshed["candidates_created_count"] >= 1

    # Re-importing the same content with a slightly different header (different SHA, same content) is content-deduped
    eml_hack_reexport = _build_eml(
        subject="Synthetic Winter Hackathon 2027",
        sender="Forwarder <events@abes.ac.in>",
        body="Join our 36-hour hackathon. Register at https://events.demo.college.edu/hack",
    )
    resp2 = client.post(
        "/api/v1/admin/imports",
        headers=adm_hdr,
        files=[("files", ("hack_reexport.eml", eml_hack_reexport, "message/rfc822"))],
    )
    assert resp2.status_code == 202
    b2_id = resp2.json()["id"]

    with session_factory() as db:
        import uuid

        job2 = db.scalar(select(Job).where(Job.status == "pending"))
        assert job2 is not None
        IntelligencePipelineService(llm_adapter=MockLLMAdapter()).process_source_message(
            db, uuid.UUID(job2.payload_json["source_message_id"])
        )
        job2.status = "completed"
        db.commit()
        ManualImportService(settings).reconcile_batch(db, uuid.UUID(b2_id))

    b2 = client.get(f"/api/v1/admin/imports/{b2_id}").json()
    assert b2["duplicate_count"] == 1
    assert b2["candidates_created_count"] == 0

    # Simulate failed job -> retry resets and reprocesses
    with session_factory() as db:
        import uuid

        j = db.scalar(select(Job))
        assert j is not None
        j.status = "failed"
        j.last_error = "Simulated transient failure"
        db.commit()
        batch_id_for_retry = b2_id
    retry_resp = client.post(f"/api/v1/admin/imports/{batch_id_for_retry}/retry", headers=adm_hdr)
    assert retry_resp.status_code == 200

    # Personal-flagged candidate cannot be published to PUBLIC OR COHORT, nor updated to PUBLIC/COHORT later
    with session_factory() as db:
        c = db.scalar(select(AnnouncementCandidate))
        assert c is not None
        c.privacy_flags_json = ["personal_only"]
        c.review_status = "pending"
        db.commit()
        cand_id = str(c.id)

    assert (
        client.post(
            f"/api/v1/admin/candidates/{cand_id}/publish", headers=adm_hdr, json={"visibility": "PUBLIC"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/admin/candidates/{cand_id}/publish", headers=adm_hdr, json={"visibility": "COHORT"}
        ).status_code
        == 400
    )
    ok_pers = client.post(
        f"/api/v1/admin/candidates/{cand_id}/publish", headers=adm_hdr, json={"visibility": "PERSONAL"}
    )
    assert ok_pers.status_code == 200
    ann_id = ok_pers.json()["id"]
    assert (
        client.patch(
            f"/api/v1/admin/announcements/{ann_id}", headers=adm_hdr, json={"visibility": "COHORT"}
        ).status_code
        == 400
    )
