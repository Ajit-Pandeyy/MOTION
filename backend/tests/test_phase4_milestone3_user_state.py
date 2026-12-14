from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.security import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, sign_payload
from app.main import create_app
from app.modules.announcements_moderation.models import Announcement
from app.modules.bookmarks_personalization.models import Bookmark
from app.modules.users_institutions.models import Institution, User, UserProfile


@pytest.fixture
def m3_env(tmp_path):
    db_file = tmp_path / "m3_test.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    settings = Settings(
        app_env="test",
        secret_key="m3-test-secret-key",
        csrf_secret="m3-test-csrf-secret",
    )

    app = create_app()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings

    with SessionLocal() as db:
        inst = Institution(
            name="Demo Tech",
            slug="demo-tech",
            domain="demo.edu",
            timezone="Asia/Kolkata",
            settings_json={},
        )
        db.add(inst)
        db.flush()

        user_a = User(
            institution_id=inst.id,
            email="a@demo.edu",
            display_name="Student A",
            role="student",
            account_status="approved",
            is_active=True,
        )
        user_b = User(
            institution_id=inst.id,
            email="b@demo.edu",
            display_name="Student B",
            role="student",
            account_status="approved",
            is_active=True,
        )
        db.add_all([user_a, user_b])
        db.flush()

        db.add(
            UserProfile(
                user_id=user_a.id,
                branch="CSE",
                graduation_year=2027,
                semester=6,
                cohort_verified=True,
                interests_json=[],
            )
        )
        db.add(
            UserProfile(
                user_id=user_b.id,
                branch="ECE",
                graduation_year=2028,
                semester=4,
                cohort_verified=True,
                interests_json=[],
            )
        )

        pub_ann = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="m3-pub",
            title="Public Hackathon",
            category="hackathons_competitions",
            visibility="PUBLIC",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        ece_cohort_ann = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="m3-ece",
            title="ECE Cohort Workshop",
            category="workshops_events",
            branches_json=["ECE"],
            visibility="COHORT",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        b_personal_ann = Announcement(
            institution_id=inst.id,
            owner_user_id=user_b.id,
            canonical_fingerprint="m3-b-pers",
            title="Student B Personal Notice",
            category="academic",
            visibility="PERSONAL",
            publication_status="published",
            published_at=datetime.now(UTC),
        )
        db.add_all([pub_ann, ece_cohort_ann, b_personal_ann])
        db.commit()

        ctx = {
            "inst_id": str(inst.id),
            "user_a_id": str(user_a.id),
            "user_b_id": str(user_b.id),
            "pub_id": str(pub_ann.id),
            "ece_id": str(ece_cohort_ann.id),
            "b_personal_id": str(b_personal_ann.id),
        }

    client = TestClient(app)
    yield client, SessionLocal, settings, ctx


def _auth_as(
    client: TestClient,
    settings: Settings,
    user_id: str,
    inst_id: str,
    csrf: str = "csrf-tok",
) -> dict[str, str]:
    cookie = sign_payload(
        {"user_id": user_id, "institution_id": inst_id, "session_version": 1},
        settings.secret_key,
    )
    client.cookies.set(SESSION_COOKIE_NAME, cookie)
    client.cookies.set(CSRF_COOKIE_NAME, csrf)
    return {"X-CSRF-Token": csrf}


def test_unauthenticated_access_to_private_endpoints_returns_401(m3_env) -> None:
    client, _, _, ctx = m3_env
    assert client.get("/api/v1/profile").status_code == 401
    assert client.patch("/api/v1/profile", json={"branch": "IT"}).status_code == 401
    assert client.get("/api/v1/preferences").status_code == 401
    assert client.put("/api/v1/preferences", json={"preferred_categories": []}).status_code == 401
    assert client.get("/api/v1/bookmarks").status_code == 401
    assert client.post(f"/api/v1/bookmarks/{ctx['pub_id']}").status_code == 401
    assert client.delete(f"/api/v1/bookmarks/{ctx['pub_id']}").status_code == 401


def test_profile_retrieval_partial_update_validation_and_privacy(m3_env) -> None:
    client, _, settings, ctx = m3_env
    headers = _auth_as(client, settings, ctx["user_a_id"], ctx["inst_id"])

    # Initial profile
    g1 = client.get("/api/v1/profile")
    assert g1.status_code == 200
    d1 = g1.json()
    assert d1["full_name"] == "Student A"
    assert d1["branch"] == "CSE"
    assert "user_id" not in d1
    assert "email" not in d1
    assert "encrypted_token_cache" not in d1

    # Partial update preserves unspecified branch/semester
    p1 = client.patch(
        "/api/v1/profile",
        headers=headers,
        json={"degree_program": "B.Tech", "academic_year": 3, "skills": ["Python", "python", "FastAPI"]},
    )
    assert p1.status_code == 200
    dp = p1.json()
    assert dp["degree_program"] == "B.Tech"
    assert dp["academic_year"] == 3
    assert dp["branch"] == "CSE"
    assert dp["semester"] == 6
    assert dp["skills"] == ["Python", "FastAPI"]

    # Validation rejections
    assert client.patch("/api/v1/profile", headers=headers, json={"semester": 9}).status_code == 422
    assert client.patch("/api/v1/profile", headers=headers, json={"academic_year": 0}).status_code == 422
    assert client.patch("/api/v1/profile", headers=headers, json={"graduation_year": 1999}).status_code == 422


def test_preferences_validation_dedup_and_persistence(m3_env) -> None:
    client, _, settings, ctx = m3_env
    headers = _auth_as(client, settings, ctx["user_a_id"], ctx["inst_id"])

    # Invalid category rejected
    bad = client.put(
        "/api/v1/preferences",
        headers=headers,
        json={"preferred_categories": ["invalid_cat"]},
    )
    assert bad.status_code == 422

    # Valid update deduplicates
    upd = client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "preferred_categories": ["hackathons_competitions", "hackathons_competitions", "career_opportunities"],
            "opportunity_interests": ["GSoC", "gsoc", "Hackathons"],
            "technology_interests": ["Python", "React"],
            "career_domains": ["Backend"],
            "learning_interests": ["Distributed Systems"],
        },
    )
    assert upd.status_code == 200
    data = upd.json()
    assert data["preferred_categories"] == ["hackathons_competitions", "career_opportunities"]
    assert data["opportunity_interests"] == ["GSoC", "Hackathons"]

    # Persists across GET
    assert client.get("/api/v1/preferences").json() == data


def test_bookmarks_idempotency_isolation_and_visibility_changes(m3_env) -> None:
    client, SessionLocal, settings, ctx = m3_env
    headers_a = _auth_as(client, settings, ctx["user_a_id"], ctx["inst_id"])

    # Cannot bookmark inaccessible COHORT (ECE) or User B's PERSONAL announcement
    assert client.post(f"/api/v1/bookmarks/{ctx['ece_id']}", headers=headers_a).status_code == 404
    assert client.post(f"/api/v1/bookmarks/{ctx['b_personal_id']}", headers=headers_a).status_code == 404

    # Bookmark PUBLIC announcement idempotently
    b1 = client.post(f"/api/v1/bookmarks/{ctx['pub_id']}", headers=headers_a)
    b2 = client.post(f"/api/v1/bookmarks/{ctx['pub_id']}", headers=headers_a)
    assert b1.status_code == 200 and b2.status_code == 200

    with SessionLocal() as db:
        assert len(db.scalars(select(Bookmark)).all()) == 1

    # User B does NOT see User A's bookmark
    _auth_as(client, settings, ctx["user_b_id"], ctx["inst_id"])
    assert client.get("/api/v1/bookmarks").json()["total"] == 0

    # Switch back to User A; if announcement becomes unpublished, it disappears from GET /bookmarks
    _auth_as(client, settings, ctx["user_a_id"], ctx["inst_id"])
    assert client.get("/api/v1/bookmarks").json()["total"] == 1

    with SessionLocal() as db:
        import uuid

        ann = db.get(Announcement, uuid.UUID(ctx["pub_id"]))
        ann.publication_status = "archived"
        db.commit()

    assert client.get("/api/v1/bookmarks").json()["total"] == 0

    # Delete bookmark (and deleting again is idempotent)
    d1 = client.delete(f"/api/v1/bookmarks/{ctx['pub_id']}", headers=headers_a)
    d2 = client.delete(f"/api/v1/bookmarks/{ctx['pub_id']}", headers=headers_a)
    assert d1.status_code == 200 and d2.status_code == 200
