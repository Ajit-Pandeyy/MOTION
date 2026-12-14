from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import get_rate_limiter
from app.core.security import SESSION_COOKIE_NAME, sign_payload
from app.main import app
from app.modules.announcements_moderation.models import Announcement
from app.modules.users_institutions.models import Institution, User, UserProfile


@pytest.fixture
def auth_env() -> Generator[tuple[TestClient, sessionmaker, Settings, dict[str, str]], None, None]:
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
        secret_key="test-secret-key-phase451",
        csrf_secret="test-csrf-secret-phase451",
        auth_login_rate_limit_per_minute=5,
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
        inst = Institution(
            name="ABES Engineering College",
            slug="abes",
            domain="abes.ac.in",
            timezone="Asia/Kolkata",
            settings_json={},
        )
        db.add(inst)
        db.flush()

        pub_ann = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="auth-pub-1",
            title="ABES Public Notice",
            category="notices_administration",
            visibility="PUBLIC",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        ece_cohort = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="auth-cohort-ece",
            title="ECE Verified Cohort Drive",
            category="internships_placements",
            branches_json=["ECE"],
            deadline_at=datetime.now(UTC) + timedelta(days=5),
            visibility="COHORT",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        db.add_all([pub_ann, ece_cohort])
        db.commit()
        ctx = {
            "inst_id": str(inst.id),
            "pub_id": str(pub_ann.id),
            "ece_cohort_id": str(ece_cohort.id),
        }

    client = TestClient(app)
    yield client, TestingSessionLocal, settings, ctx
    app.dependency_overrides.clear()
    get_rate_limiter().clear()


def _csrf_headers(client: TestClient) -> dict[str, str]:
    resp = client.get("/api/v1/auth/csrf")
    assert resp.status_code == 200
    return {"X-CSRF-Token": resp.json()["csrf_token"]}


def test_registration_validation_domain_and_injection_protection(auth_env) -> None:
    client, session_factory, _, _ = auth_env
    headers = _csrf_headers(client)

    # Reject missing CSRF
    no_csrf = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ajit Pandey",
            "email": "ajit@abes.ac.in",
            "institution_slug": "abes",
            "password": "correct horse battery staple",
        },
    )
    assert no_csrf.status_code == 403

    # Reject deceptive/invalid domains
    for bad_email in [
        "ajit@gmail.com",
        "ajit@sub.abes.ac.in",
        "ajit@fakeabes.ac.in",
        "Ajit <ajit@abes.ac.in>",
    ]:
        r = client.post(
            "/api/v1/auth/register",
            headers=headers,
            json={
                "full_name": "Ajit Pandey",
                "email": bad_email,
                "institution_slug": "abes",
                "password": "correct horse battery staple",
            },
        )
        assert r.status_code == 422

    # Reject role / account_status injection
    inj = client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Ajit Pandey",
            "email": "ajit@abes.ac.in",
            "institution_slug": "abes",
            "password": "correct horse battery staple",
            "role": "admin",
            "account_status": "approved",
        },
    )
    assert inj.status_code == 422

    # Valid registration normalizes email and hashes password with Argon2id
    ok = client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "  Ajit   Pandey ",
            "email": "  Ajit.Pandey@ABES.AC.IN ",
            "institution_slug": "abes",
            "password": "correct horse battery staple",
        },
    )
    assert ok.status_code == 201
    assert ok.json()["status"] == "pending_approval"

    # Duplicate normalized email -> 409
    dup = client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Ajit Pandey",
            "email": "ajit.pandey@abes.ac.in",
            "institution_slug": "abes",
            "password": "another valid passphrase",
        },
    )
    assert dup.status_code == 409

    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "ajit.pandey@abes.ac.in"))
        assert user is not None
        assert user.display_name == "Ajit Pandey"
        assert user.role == "student"
        assert user.account_status == "pending_approval"
        assert user.password_hash is not None
        assert user.password_hash.startswith("$argon2id$")
        assert "correct horse" not in user.password_hash
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
        assert profile is not None
        assert profile.cohort_verified is False


def test_pending_approved_suspended_revocation_and_csrf_flow(auth_env) -> None:
    client, session_factory, settings, ctx = auth_env
    headers = _csrf_headers(client)

    client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Priya Sharma",
            "email": "priya@abes.ac.in",
            "institution_slug": "abes",
            "password": "secure student passphrase",
        },
    )

    # Wrong password -> generic 401
    bad_login = client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "priya@abes.ac.in", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Pending user can log in and view /auth/me, but gets 403 on feeds/profile/bookmarks/recommendations
    login_resp = client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "priya@abes.ac.in", "password": "secure student passphrase"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["account_status"] == "pending_approval"
    assert "password_hash" not in login_resp.json()

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["account_status"] == "pending_approval"

    assert client.get("/api/v1/announcements").status_code == 403
    assert client.get("/api/v1/recommendations").status_code == 403
    assert client.get("/api/v1/profile").status_code == 403
    assert client.get("/api/v1/bookmarks").status_code == 403
    assert client.get("/api/v1/auth/microsoft/login").status_code == 403

    # Approve user in isolated DB fixture
    with session_factory() as db:
        u = db.scalar(select(User).where(User.email == "priya@abes.ac.in"))
        assert u is not None
        u.account_status = "approved"
        db.commit()
        uid = str(u.id)

    # Approved student accesses PUBLIC feed, but self-edited branch="ECE" must NOT unlock COHORT
    new_csrf = client.get("/api/v1/auth/me").json()["csrf_token"]
    assert client.get("/api/v1/announcements").status_code == 200
    patch_prof = client.patch(
        "/api/v1/profile",
        headers={"X-CSRF-Token": new_csrf},
        json={"branch": "ECE"},
    )
    assert patch_prof.status_code == 200
    feed_ids = {item["id"] for item in client.get("/api/v1/announcements").json()["items"]}
    assert ctx["pub_id"] in feed_ids
    assert ctx["ece_cohort_id"] not in feed_ids

    # Student cannot initiate Microsoft OAuth
    assert client.get("/api/v1/auth/microsoft/login").status_code == 403

    # Legacy cookie without session_version is rejected
    legacy_cookie = sign_payload({"user_id": uid, "institution_id": ctx["inst_id"]}, settings.secret_key)
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE_NAME, legacy_cookie)
    assert client.get("/api/v1/auth/me").status_code == 401

    # Re-login and test logout revocation
    client.cookies.clear()
    headers2 = _csrf_headers(client)
    relogin = client.post(
        "/api/v1/auth/login",
        headers=headers2,
        json={"email": "priya@abes.ac.in", "password": "secure student passphrase"},
    )
    assert relogin.status_code == 200
    saved_cookie = relogin.cookies.get(SESSION_COOKIE_NAME)
    logout_csrf = relogin.json()["csrf_token"]

    out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": logout_csrf})
    assert out.status_code == 200

    # Replaying old session cookie after logout must fail because session_version incremented
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE_NAME, saved_cookie)
    assert client.get("/api/v1/auth/me").status_code == 401

    # Suspended account cannot log in
    with session_factory() as db:
        u = db.scalar(select(User).where(User.email == "priya@abes.ac.in"))
        assert u is not None
        u.account_status = "suspended"
        db.commit()

    headers3 = _csrf_headers(client)
    susp = client.post(
        "/api/v1/auth/login",
        headers=headers3,
        json={"email": "priya@abes.ac.in", "password": "secure student passphrase"},
    )
    assert susp.status_code == 403


def test_login_rate_limiting_and_unauthenticated_microsoft_block(auth_env) -> None:
    client, _, _, _ = auth_env
    assert client.get("/api/v1/auth/microsoft/login").status_code == 401
    assert client.get("/api/v1/auth/microsoft/callback", params={"code": "x", "state": "y"}).status_code == 401

    headers = _csrf_headers(client)
    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": "nobody@abes.ac.in", "password": "wrong-password"},
        )
        assert r.status_code == 401
    limited = client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "nobody@abes.ac.in", "password": "wrong-password"},
    )
    assert limited.status_code == 429
