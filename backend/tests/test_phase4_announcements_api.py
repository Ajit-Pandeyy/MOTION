from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.security import SESSION_COOKIE_NAME, sign_payload
from app.main import create_app
from app.modules.announcements_moderation.models import Announcement
from app.modules.users_institutions.models import Institution, User, UserProfile
from scripts.seed_dev_announcements import seed_development_data


@pytest.fixture
def phase4_api(tmp_path):
    db_file = tmp_path / "phase4_api.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    settings = Settings(
        app_env="test",
        secret_key="phase4-test-secret-key",
        csrf_secret="phase4-test-csrf-secret",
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

    now = datetime.now(UTC)
    with SessionLocal() as db:
        inst = Institution(name="Demo Inst", slug="demo", domain="demo.edu", timezone="Asia/Kolkata", settings_json={})
        db.add(inst)
        db.flush()

        cse_user = User(
            institution_id=inst.id,
            email="cse@demo.edu",
            display_name="CSE Student",
            role="student",
            account_status="approved",
            is_active=True,
        )
        ece_user = User(
            institution_id=inst.id,
            email="ece@demo.edu",
            display_name="ECE Student",
            role="student",
            account_status="approved",
            is_active=True,
        )
        db.add_all([cse_user, ece_user])
        db.flush()

        db.add(
            UserProfile(
                user_id=cse_user.id,
                branch="CSE",
                graduation_year=2027,
                semester=6,
                cohort_verified=True,
                interests_json=[],
            )
        )
        db.add(
            UserProfile(
                user_id=ece_user.id,
                branch="ECE",
                graduation_year=2028,
                semester=4,
                cohort_verified=True,
                interests_json=[],
            )
        )

        # 1. PUBLIC published hackathon
        pub_hack = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="fp-pub-hack",
            title="Public Campus Hackathon",
            description="Open to all students.",
            organizer="Coding Club",
            category="hackathons_competitions",
            subcategory="hackathon",
            deadline_at=now + timedelta(days=5),
            tags_json=["hackathon"],
            visibility="PUBLIC",
            publication_status="published",
            published_at=now - timedelta(hours=1),
        )
        # 2. COHORT published internship (CSE 2027 Sem 6)
        cohort_intern = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="fp-cohort-cse",
            title="CSE 2027 Cohort Internship",
            description="Restricted to CSE Sem 6.",
            organizer="TPO",
            category="internships_placements",
            subcategory="internship_drive",
            deadline_at=now + timedelta(days=2),
            branches_json=["CSE"],
            years_json=[2027],
            semesters_json=[6],
            tags_json=["internship"],
            visibility="COHORT",
            publication_status="published",
            published_at=now - timedelta(hours=2),
        )
        # 3. PERSONAL announcement (must NEVER appear in general feed)
        personal_notice = Announcement(
            institution_id=inst.id,
            owner_user_id=cse_user.id,
            canonical_fingerprint="fp-personal",
            title="Personal Library Overdue",
            description="Private notice for CSE student.",
            organizer="Library",
            category="academic",
            visibility="PERSONAL",
            publication_status="published",
            published_at=now,
        )
        # 4. Ongoing event with future end_at but past start_at and NO deadline (must NOT be in /upcoming)
        end_only_event = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="fp-end-only",
            title="Ongoing Fair (No Deadline)",
            description="Started yesterday, ends in 3 days.",
            organizer="Student Council",
            category="workshops_events",
            subcategory="campus_sports",
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=3),
            deadline_at=None,
            visibility="PUBLIC",
            publication_status="published",
            published_at=now - timedelta(hours=3),
        )
        db.add_all([pub_hack, cohort_intern, personal_notice, end_only_event])
        db.commit()

        ids = {
            "cse_user_id": str(cse_user.id),
            "ece_user_id": str(ece_user.id),
            "inst_id": str(inst.id),
            "pub_hack_id": str(pub_hack.id),
            "cohort_intern_id": str(cohort_intern.id),
            "personal_id": str(personal_notice.id),
        }

    client = TestClient(app)
    yield client, SessionLocal, settings, ids


def test_unauthenticated_feed_fails_closed_on_cohort_and_excludes_personal(phase4_api) -> None:
    client, _, _, ids = phase4_api
    # Anonymous callers must receive 401 on all institutional announcement endpoints
    assert client.get("/api/v1/announcements").status_code == 401
    assert client.get("/api/v1/announcements/categories").status_code == 401
    assert client.get("/api/v1/announcements/upcoming").status_code == 401
    assert client.get(f"/api/v1/announcements/{ids['pub_hack_id']}").status_code == 401
    assert client.get(f"/api/v1/announcements/{ids['cohort_intern_id']}").status_code == 401
    assert client.get(f"/api/v1/announcements/{ids['personal_id']}").status_code == 401


def test_cohort_visibility_enforced_for_eligible_vs_ineligible_students(phase4_api) -> None:
    client, _, settings, ids = phase4_api

    # Eligible CSE student sees COHORT internship, but NOT PERSONAL in general feed
    cse_cookie = sign_payload(
        {"user_id": ids["cse_user_id"], "institution_id": ids["inst_id"], "session_version": 1},
        settings.secret_key,
    )
    client.cookies.set(SESSION_COOKIE_NAME, cse_cookie)
    cse_resp = client.get("/api/v1/announcements").json()
    cse_ids = {item["id"] for item in cse_resp["items"]}
    assert ids["cohort_intern_id"] in cse_ids
    assert ids["personal_id"] not in cse_ids

    # Ensure zero source/internal leakage
    for item in cse_resp["items"]:
        assert "raw_body_text" not in item
        assert "owner_user_id" not in item
        assert "canonical_fingerprint" not in item

    # Ineligible ECE student does NOT see CSE COHORT internship
    ece_cookie = sign_payload(
        {"user_id": ids["ece_user_id"], "institution_id": ids["inst_id"], "session_version": 1},
        settings.secret_key,
    )
    client.cookies.set(SESSION_COOKIE_NAME, ece_cookie)
    ece_resp = client.get("/api/v1/announcements").json()
    ece_ids = {item["id"] for item in ece_resp["items"]}
    assert ids["cohort_intern_id"] not in ece_ids
    assert client.get(f"/api/v1/announcements/{ids['cohort_intern_id']}").status_code == 404
    assert client.get(f"/api/v1/announcements/{ids['personal_id']}").status_code == 404


def test_search_category_pagination_sorting_and_upcoming_semantics(phase4_api) -> None:
    client, _, settings, ids = phase4_api
    ece_cookie = sign_payload(
        {"user_id": ids["ece_user_id"], "institution_id": ids["inst_id"], "session_version": 1},
        settings.secret_key,
    )
    client.cookies.set(SESSION_COOKIE_NAME, ece_cookie)

    # Pagination
    p1 = client.get("/api/v1/announcements", params={"page": 1, "page_size": 1}).json()
    assert len(p1["items"]) == 1
    assert p1["pagination"]["total_items"] == 2
    assert p1["pagination"]["total_pages"] == 2
    assert p1["pagination"]["has_next"] is True
    assert p1["pagination"]["has_prev"] is False

    # Search & category filter
    filtered = client.get(
        "/api/v1/announcements",
        params={"q": "Hackathon", "category": "hackathons_competitions", "subcategory": "hackathon"},
    ).json()
    assert filtered["pagination"]["total_items"] == 1
    assert filtered["items"][0]["id"] == ids["pub_hack_id"]

    # Categories endpoint
    cats = client.get("/api/v1/announcements/categories").json()
    assert {c["category"]: c["count"] for c in cats} == {
        "hackathons_competitions": 1,
        "workshops_events": 1,
    }

    # Upcoming endpoint excludes end_at-only past-start events
    upcoming = client.get("/api/v1/announcements/upcoming").json()
    upcoming_ids = [item["id"] for item in upcoming]
    assert upcoming_ids == [ids["pub_hack_id"]]


def test_seed_script_is_idempotent(phase4_api) -> None:
    _, SessionLocal, _, _ = phase4_api
    with SessionLocal() as db:
        c1, s1 = seed_development_data(db)
        assert c1 == 12
        assert s1 == 0
        c2, s2 = seed_development_data(db)
        assert c2 == 0
        assert s2 == 12
