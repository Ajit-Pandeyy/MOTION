import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.cli import promote_admin, provision_admin
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import get_rate_limiter
from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, sign_payload
from app.main import app
from app.modules.announcements_moderation.models import Announcement, AnnouncementSource
from app.modules.background_jobs.models import AuditLog
from app.modules.bookmarks_personalization.models import Bookmark
from app.modules.classification_extraction.models import AnnouncementCandidate, ExtractionRun
from app.modules.deduplication.service import compute_candidate_fingerprint
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, User, UserProfile


@pytest.fixture
def mod_env() -> Generator[tuple[TestClient, sessionmaker, Settings, dict[str, str]], None, None]:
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
        secret_key="test-secret-key-phase453",
        csrf_secret="test-csrf-secret-phase453",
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

        mod = User(
            institution_id=abes.id,
            email="mod@abes.ac.in",
            display_name="ABES Moderator",
            role="moderator",
            account_status="approved",
            is_active=True,
        )
        student = User(
            institution_id=abes.id,
            email="student@abes.ac.in",
            display_name="Approved Student",
            role="student",
            account_status="approved",
            approved_at=datetime.now(UTC),
            is_active=True,
        )
        pending_student = User(
            institution_id=abes.id,
            email="pending@abes.ac.in",
            display_name="Pending Student",
            role="student",
            account_status="pending_approval",
            is_active=True,
        )
        db.add_all([mod, student, pending_student])
        db.flush()

        db.add(UserProfile(user_id=student.id, branch="CSE", cohort_verified=True, interests_json=[]))
        db.add(UserProfile(user_id=pending_student.id, branch="CSE", cohort_verified=False, interests_json=[]))

        conn = MailConnection(
            user_id=admin.id,
            institution_id=abes.id,
            provider="microsoft_graph",
            mailbox_email="notices@abes.ac.in",
            status="connected",
        )
        db.add(conn)
        db.flush()

        src = SourceMessage(
            institution_id=abes.id,
            owner_user_id=admin.id,
            mail_connection_id=conn.id,
            external_message_id="ext-453-1",
            sender_email="tpo@abes.ac.in",
            subject="Synthetic Buildathon Notice",
            received_at=datetime.now(UTC),
            raw_body_text="CONFIDENTIAL RAW BODY DO NOT EXPOSE",
            normalized_text="Synthetic Buildathon Notice",
            extracted_urls_json=["https://events.demo.college.edu/buildathon"],
        )
        db.add(src)
        db.flush()

        run = ExtractionRun(source_message_id=src.id, pipeline_version="v1", provider="deterministic")
        db.add(run)
        db.flush()

        cand1 = AnnouncementCandidate(
            institution_id=abes.id,
            owner_user_id=admin.id,
            source_message_id=src.id,
            extraction_run_id=run.id,
            title="Synthetic Campus Buildathon",
            description="36-hour synthetic hackathon.",
            organizer="Coding Club",
            category="hackathons_competitions",
            subcategory="hackathon",
            deadline_at=datetime.now(UTC) + timedelta(days=7),
            confidence=0.92,
            candidate_fingerprint=compute_candidate_fingerprint("Synthetic Campus Buildathon", "Coding Club"),
            privacy_flags_json=[],
            review_status="pending",
        )
        cand_personal = AnnouncementCandidate(
            institution_id=abes.id,
            owner_user_id=admin.id,
            source_message_id=src.id,
            extraction_run_id=run.id,
            title="Private Hostel Fee Reminder",
            category="notices_administration",
            confidence=0.85,
            candidate_fingerprint=compute_candidate_fingerprint("Private Hostel Fee Reminder"),
            privacy_flags_json=["personal_only"],
            review_status="pending",
        )
        existing_pub = Announcement(
            institution_id=abes.id,
            canonical_fingerprint="existing-pub-453",
            title="Existing Seed Notice",
            category="academic",
            visibility="PUBLIC",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        db.add_all([cand1, cand_personal, existing_pub])
        db.flush()
        db.add(Bookmark(user_id=student.id, announcement_id=existing_pub.id))
        db.commit()

        ctx = {
            "admin_id": str(admin.id),
            "mod_id": str(mod.id),
            "student_id": str(student.id),
            "pending_id": str(pending_student.id),
            "inst_id": str(abes.id),
            "cand1_id": str(cand1.id),
            "cand_personal_id": str(cand_personal.id),
            "existing_pub_id": str(existing_pub.id),
        }

    client = TestClient(app)
    yield client, TestingSessionLocal, settings, ctx
    app.dependency_overrides.clear()
    get_rate_limiter().clear()


def _as_user(client: TestClient, settings: Settings, user_id: str, inst_id: str, version: int = 1) -> dict[str, str]:
    client.cookies.clear()
    cookie = sign_payload(
        {"user_id": user_id, "institution_id": inst_id, "session_version": version},
        settings.secret_key,
    )
    client.cookies.set(SESSION_COOKIE_NAME, cookie)
    client.cookies.set(CSRF_COOKIE_NAME, "csrf-453")
    return {"X-CSRF-Token": "csrf-453"}


def test_pending_suspend_reactivate_preserves_pending_and_promote_admin_preserves_data(mod_env) -> None:
    client, session_factory, settings, ctx = mod_env
    adm_hdr = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])

    # Suspend pending student, then reactivate -> must return to pending_approval, NOT approved
    s_resp = client.post(f"/api/v1/admin/students/{ctx['pending_id']}/suspend", headers=adm_hdr)
    assert s_resp.status_code == 200
    assert s_resp.json()["account_status"] == "suspended"

    r_resp = client.post(f"/api/v1/admin/students/{ctx['pending_id']}/reactivate", headers=adm_hdr)
    assert r_resp.status_code == 200
    assert r_resp.json()["account_status"] == "pending_approval"

    # Reactivated pending student must still be blocked from announcements
    _as_user(client, settings, ctx["pending_id"], ctx["inst_id"], version=2)
    assert client.get("/api/v1/announcements").status_code == 403

    # Explicit CLI promotion preserves profile & bookmarks and bumps session_version
    with session_factory() as db:
        promoted = promote_admin(db, settings, email="student@abes.ac.in")
        assert promoted.role == "admin"
        assert promoted.session_version == 2
        bms = db.scalars(select(Bookmark).where(Bookmark.user_id == promoted.id)).all()
        assert len(bms) == 1
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "admin_promoted"))
        assert audit is not None


def test_overview_scoping_and_candidate_moderation_publish_unpublish_flow(mod_env) -> None:
    client, session_factory, settings, ctx = mod_env

    # Moderator overview hides student counts
    _as_user(client, settings, ctx["mod_id"], ctx["inst_id"])
    mod_ov = client.get("/api/v1/admin/overview").json()
    assert mod_ov["role"] == "moderator"
    assert mod_ov["total_students"] is None
    assert mod_ov["pending_candidates"] == 2

    # Admin overview includes student counts
    adm_hdr = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    adm_ov = client.get("/api/v1/admin/overview").json()
    assert adm_ov["total_students"] == 2
    assert adm_ov["pending_approvals"] == 1

    # Candidate detail minimizes source provenance (never exposes raw_body_text)
    cand_detail = client.get(f"/api/v1/admin/candidates/{ctx['cand1_id']}").json()
    assert "CONFIDENTIAL RAW BODY" not in str(cand_detail)
    assert cand_detail["source"]["sender_email"] == "tpo@abes.ac.in"

    # Personal-flagged candidate cannot be published as PUBLIC
    bad_pub = client.post(
        f"/api/v1/admin/candidates/{ctx['cand_personal_id']}/publish",
        headers=adm_hdr,
        json={"visibility": "PUBLIC"},
    )
    assert bad_pub.status_code == 400

    # Publish valid candidate
    pub = client.post(
        f"/api/v1/admin/candidates/{ctx['cand1_id']}/publish",
        headers=adm_hdr,
        json={"visibility": "PUBLIC", "reason": "Verified campus event"},
    )
    assert pub.status_code == 200
    ann_id = pub.json()["id"]

    # Duplicate publication attempt is rejected (409)
    dup_pub = client.post(
        f"/api/v1/admin/candidates/{ctx['cand1_id']}/publish",
        headers=adm_hdr,
        json={"visibility": "PUBLIC"},
    )
    assert dup_pub.status_code == 409

    # Student can now discover published announcement in feed and recommendations
    _as_user(client, settings, ctx["student_id"], ctx["inst_id"])
    feed_ids = {i["id"] for i in client.get("/api/v1/announcements").json()["items"]}
    assert ann_id in feed_ids
    rec_ids = {i["announcement"]["id"] for i in client.get("/api/v1/recommendations").json()["items"]}
    assert ann_id in rec_ids

    # Admin unpublishes announcement -> disappears from student feed & recommendations, provenance preserved
    adm_hdr = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    unpub = client.post(
        f"/api/v1/admin/announcements/{ann_id}/unpublish",
        headers=adm_hdr,
        json={"reason": "Event postponed"},
    )
    assert unpub.status_code == 200
    assert unpub.json()["publication_status"] == "unpublished"

    _as_user(client, settings, ctx["student_id"], ctx["inst_id"])
    feed_ids_after = {i["id"] for i in client.get("/api/v1/announcements").json()["items"]}
    assert ann_id not in feed_ids_after

    with session_factory() as db:
        assert (
            db.scalar(select(AnnouncementSource).where(AnnouncementSource.announcement_id == uuid.UUID(ann_id)))
            is not None
        )
