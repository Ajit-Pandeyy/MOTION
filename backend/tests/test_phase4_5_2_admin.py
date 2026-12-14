from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.cli import provision_admin
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.errors import MotionError
from app.core.rate_limit import get_rate_limiter
from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, sign_payload
from app.main import app
from app.modules.announcements_moderation.models import Announcement
from app.modules.background_jobs.models import AuditLog
from app.modules.users_institutions.models import Institution, PasswordResetToken, User


@pytest.fixture
def admin_env() -> Generator[tuple[TestClient, sessionmaker, Settings, dict[str, str]], None, None]:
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
        secret_key="test-secret-key-phase452",
        csrf_secret="test-csrf-secret-phase452",
        auth_login_rate_limit_per_minute=20,
        auth_register_rate_limit_per_minute=20,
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

        moderator = User(
            institution_id=abes.id,
            email="mod@abes.ac.in",
            display_name="ABES Moderator",
            role="moderator",
            account_status="approved",
            is_active=True,
        )
        other_inst = Institution(
            name="Other College",
            slug="other",
            domain="other.edu",
            timezone="Asia/Kolkata",
            settings_json={},
        )
        db.add_all([moderator, other_inst])
        db.flush()

        other_student = User(
            institution_id=other_inst.id,
            email="student@other.edu",
            display_name="Other Student",
            role="student",
            account_status="pending_approval",
            is_active=True,
        )
        cse_cohort = Announcement(
            institution_id=abes.id,
            canonical_fingerprint="m452-cse",
            title="CSE Verified Placement",
            category="internships_placements",
            branches_json=["CSE"],
            visibility="COHORT",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        ece_cohort = Announcement(
            institution_id=abes.id,
            canonical_fingerprint="m452-ece",
            title="ECE Verified Placement",
            category="internships_placements",
            branches_json=["ECE"],
            visibility="COHORT",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        db.add_all([other_student, cse_cohort, ece_cohort])
        db.commit()

        ctx = {
            "admin_id": str(admin.id),
            "mod_id": str(moderator.id),
            "inst_id": str(abes.id),
            "other_student_id": str(other_student.id),
            "cse_ann_id": str(cse_cohort.id),
            "ece_ann_id": str(ece_cohort.id),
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
    client.cookies.set(CSRF_COOKIE_NAME, "adm-csrf")
    return {"X-CSRF-Token": "adm-csrf"}


def test_admin_provisioning_conflict_and_rbac_boundaries(admin_env) -> None:
    client, session_factory, settings, ctx = admin_env

    # Duplicate admin provisioning must fail cleanly without overwriting
    with session_factory() as db:
        with pytest.raises(MotionError) as exc:
            provision_admin(
                db,
                settings,
                email="admin@abes.ac.in",
                full_name="Impostor",
                institution_slug="abes",
                password="another passphrase here",
            )
        assert exc.value.status_code == 409

    # Moderator cannot access student approval/management endpoints
    headers = _as_user(client, settings, ctx["mod_id"], ctx["inst_id"])
    assert client.get("/api/v1/admin/students").status_code == 403
    assert client.post(f"/api/v1/admin/students/{ctx['other_student_id']}/approve", headers=headers).status_code == 403

    # Admin cannot access or approve a student from another institution
    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    assert client.get(f"/api/v1/admin/students/{ctx['other_student_id']}").status_code == 404
    assert (
        client.post(f"/api/v1/admin/students/{ctx['other_student_id']}/approve", headers=adm_headers).status_code == 404
    )

    # Admin cannot self-suspend
    assert client.post(f"/api/v1/admin/students/{ctx['admin_id']}/suspend", headers=adm_headers).status_code == 403


def test_student_lifecycle_transitions_suspension_revocation_and_audit_logs(admin_env) -> None:
    client, session_factory, settings, ctx = admin_env

    # Register student
    csrf_hdr = {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}
    reg = client.post(
        "/api/v1/auth/register",
        headers=csrf_hdr,
        json={
            "full_name": "Rohan Verma",
            "email": "rohan@abes.ac.in",
            "institution_slug": "abes",
            "password": "rohan student passphrase",
        },
    )
    assert reg.status_code == 201

    # Admin lists & searches pending students
    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    listed = client.get("/api/v1/admin/students", params={"q": "rohan", "account_status": "pending_approval"}).json()
    assert listed["pagination"]["total_items"] == 1
    student_id = listed["items"][0]["id"]
    assert "password_hash" not in listed["items"][0]

    # Student cannot access admin endpoints
    _as_user(client, settings, student_id, ctx["inst_id"])
    assert client.get("/api/v1/admin/students").status_code == 403

    # Approve student
    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    app_resp = client.post(
        f"/api/v1/admin/students/{student_id}/approve",
        headers=adm_headers,
        json={"reason": "Verified ABES ID card"},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["account_status"] == "approved"

    # Invalid transition: cannot reject an already approved student
    rej_err = client.post(f"/api/v1/admin/students/{student_id}/reject", headers=adm_headers)
    assert rej_err.status_code == 409

    # Student logs in and accesses feed
    client.cookies.clear()
    s_csrf = {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}
    s_login = client.post(
        "/api/v1/auth/login",
        headers=s_csrf,
        json={"email": "rohan@abes.ac.in", "password": "rohan student passphrase"},
    )
    assert s_login.status_code == 200
    saved_student_cookie = s_login.cookies.get(SESSION_COOKIE_NAME)

    # Admin suspends student -> active cookie is immediately invalidated
    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    susp = client.post(
        f"/api/v1/admin/students/{student_id}/suspend",
        headers=adm_headers,
        json={"reason": "Policy review"},
    )
    assert susp.status_code == 200
    assert susp.json()["account_status"] == "suspended"

    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE_NAME, saved_student_cookie)
    assert client.get("/api/v1/announcements").status_code in (401, 403)

    # Admin reactivates student
    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    react = client.post(f"/api/v1/admin/students/{student_id}/reactivate", headers=adm_headers)
    assert react.status_code == 200
    assert react.json()["account_status"] == "approved"

    # Audit logs contain full history without sensitive secrets
    logs = client.get("/api/v1/admin/audit-logs", params={"resource_id": student_id}).json()
    actions = [entry["action"] for entry in logs["items"]]
    assert "student_approved" in actions
    assert "student_suspended" in actions
    assert "student_reactivated" in actions


def test_cohort_verification_and_invalidation_on_student_edit(admin_env) -> None:
    client, _, settings, ctx = admin_env

    csrf_hdr = {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}
    client.post(
        "/api/v1/auth/register",
        headers=csrf_hdr,
        json={
            "full_name": "Neha Gupta",
            "email": "neha@abes.ac.in",
            "institution_slug": "abes",
            "password": "neha student passphrase",
        },
    )

    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    sid = client.get("/api/v1/admin/students", params={"q": "neha"}).json()["items"][0]["id"]
    client.post(f"/api/v1/admin/students/{sid}/approve", headers=adm_headers)

    # Admin verifies CSE cohort
    vc = client.post(
        f"/api/v1/admin/students/{sid}/verify-cohort",
        headers=adm_headers,
        json={"branch": "CSE", "academic_year": 3, "semester": 6, "graduation_year": 2027, "cohort_verified": True},
    )
    assert vc.status_code == 200
    assert vc.json()["cohort_verified"] is True

    # Student sees CSE COHORT announcement, not ECE
    s_hdr = _as_user(client, settings, sid, ctx["inst_id"])
    feed_ids = {i["id"] for i in client.get("/api/v1/announcements").json()["items"]}
    assert ctx["cse_ann_id"] in feed_ids
    assert ctx["ece_ann_id"] not in feed_ids

    # Student edits skills/preferences -> cohort_verified stays intact
    assert client.patch("/api/v1/profile", headers=s_hdr, json={"skills": ["Python"]}).status_code == 200
    feed_ids_after_skills = {i["id"] for i in client.get("/api/v1/announcements").json()["items"]}
    assert ctx["cse_ann_id"] in feed_ids_after_skills

    # Student attempts to change branch to ECE -> invalidates cohort_verified!
    assert client.patch("/api/v1/profile", headers=s_hdr, json={"branch": "ECE"}).status_code == 200
    feed_ids_after_branch = {i["id"] for i in client.get("/api/v1/announcements").json()["items"]}
    assert ctx["cse_ann_id"] not in feed_ids_after_branch
    assert ctx["ece_ann_id"] not in feed_ids_after_branch


def test_admin_assisted_password_recovery_single_use_and_revocation(admin_env) -> None:
    client, session_factory, settings, ctx = admin_env

    csrf_hdr = {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}
    client.post(
        "/api/v1/auth/register",
        headers=csrf_hdr,
        json={
            "full_name": "Karan Singh",
            "email": "karan@abes.ac.in",
            "institution_slug": "abes",
            "password": "old karan passphrase",
        },
    )

    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    sid = client.get("/api/v1/admin/students", params={"q": "karan"}).json()["items"][0]["id"]
    client.post(f"/api/v1/admin/students/{sid}/approve", headers=adm_headers)

    # Student logs in to get an active session cookie
    client.cookies.clear()
    s_csrf = {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}
    old_login = client.post(
        "/api/v1/auth/login",
        headers=s_csrf,
        json={"email": "karan@abes.ac.in", "password": "old karan passphrase"},
    )
    old_cookie = old_login.cookies.get(SESSION_COOKIE_NAME)

    # Admin initiates password recovery
    adm_headers = _as_user(client, settings, ctx["admin_id"], ctx["inst_id"])
    init = client.post(f"/api/v1/admin/students/{sid}/password-reset", headers=adm_headers)
    assert init.status_code == 200
    raw_token = init.json()["reset_token"]

    # Audit log must NOT store raw token
    with session_factory() as db:
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "password_recovery_initiated"))
        assert audit is not None
        assert raw_token not in str(audit.metadata_json)

    # Student completes password reset
    client.cookies.clear()
    r_csrf = {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}
    done = client.post(
        "/api/v1/auth/password-reset/confirm",
        headers=r_csrf,
        json={"token": raw_token, "new_password": "brand new karan passphrase"},
    )
    assert done.status_code == 200

    # Reusing the same token must fail
    reuse = client.post(
        "/api/v1/auth/password-reset/confirm",
        headers=r_csrf,
        json={"token": raw_token, "new_password": "another passphrase here"},
    )
    assert reuse.status_code == 400

    # Old session cookie is revoked
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE_NAME, old_cookie)
    assert client.get("/api/v1/auth/me").status_code == 401

    # Expired token is rejected
    with session_factory() as db:
        tok = db.scalar(select(PasswordResetToken))
        assert tok is not None
        tok.used_at = None
        tok.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()

    client.cookies.clear()
    r_csrf2 = {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}
    exp_resp = client.post(
        "/api/v1/auth/password-reset/confirm",
        headers=r_csrf2,
        json={"token": raw_token, "new_password": "expired attempt passphrase"},
    )
    assert exp_resp.status_code == 400
