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
from app.modules.bookmarks_personalization.models import Bookmark
from app.modules.users_institutions.models import Institution, User, UserProfile


@pytest.fixture
def rec_env(tmp_path):
    db_file = tmp_path / "rec_test.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    settings = Settings(
        app_env="test",
        secret_key="m4-rec-secret-key",
        csrf_secret="m4-rec-csrf-secret",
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
        inst = Institution(
            name="Demo Tech",
            slug="demo-tech",
            domain="demo.edu",
            timezone="Asia/Kolkata",
            settings_json={},
        )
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
        empty_user = User(
            institution_id=inst.id,
            email="empty@demo.edu",
            display_name="New Student",
            role="student",
            account_status="approved",
            is_active=True,
        )
        db.add_all([cse_user, empty_user])
        db.flush()

        db.add(
            UserProfile(
                user_id=cse_user.id,
                degree_program="B.Tech",
                branch="CSE",
                academic_year=3,
                graduation_year=2027,
                semester=6,
                cohort_verified=True,
                skills_json=["Python", "Kubernetes"],
                career_goals="Backend SDE internships and cloud systems",
                interests_json=["Cloud", "Open Source"],
                preferences_json={
                    "preferred_categories": ["internships_placements", "career_opportunities"],
                    "opportunity_interests": ["Internships", "Open Source"],
                    "technology_interests": ["Cloud", "Kubernetes"],
                    "career_domains": ["Backend"],
                    "learning_interests": [],
                },
            )
        )

        # High-match COHORT CSE internship with approaching deadline
        high_match = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="rec-high",
            title="Nimbus Cloud Backend SDE Internship",
            description="Summer internship using Python and Kubernetes for backend cloud systems.",
            organizer="TPO",
            category="internships_placements",
            subcategory="internship_drive",
            deadline_at=now + timedelta(days=2),
            branches_json=["CSE"],
            years_json=[2027],
            semesters_json=[6],
            tags_json=["internship", "cloud", "kubernetes"],
            visibility="COHORT",
            publication_status="published",
            published_at=now - timedelta(hours=4),
        )
        # Medium-match PUBLIC open-source clinic
        med_match = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="rec-med",
            title="Open Source & GSoC 2027 Clinic",
            description="Open source mentorship.",
            organizer="OSS Guild",
            category="career_opportunities",
            subcategory="open_source",
            start_at=now + timedelta(days=5),
            tags_json=["open_source"],
            visibility="PUBLIC",
            publication_status="published",
            published_at=now - timedelta(days=1),
        )
        # Ineligible ECE COHORT notice (must be excluded for CSE user)
        ece_only = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="rec-ece",
            title="ECE VLSI Lab Allocation",
            category="academic",
            branches_json=["ECE"],
            visibility="COHORT",
            publication_status="published",
            published_at=now,
        )
        # Expired deadline (must be excluded from active recommendations)
        expired_ann = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="rec-expired",
            title="Expired Internship",
            category="internships_placements",
            deadline_at=now - timedelta(days=1),
            visibility="PUBLIC",
            publication_status="published",
            published_at=now - timedelta(days=10),
        )
        # PERSONAL notice owned by empty_user (must be excluded for cse_user)
        other_personal = Announcement(
            institution_id=inst.id,
            owner_user_id=empty_user.id,
            canonical_fingerprint="rec-pers",
            title="Private Notice",
            category="academic",
            visibility="PERSONAL",
            publication_status="published",
            published_at=now,
        )
        # End-date only ongoing event (must NOT get deadline urgency boost)
        end_only = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="rec-end-only",
            title="Campus Sports Week",
            category="workshops_events",
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=1),
            deadline_at=None,
            visibility="PUBLIC",
            publication_status="published",
            published_at=now - timedelta(days=2),
        )

        db.add_all([high_match, med_match, ece_only, expired_ann, other_personal, end_only])
        db.flush()
        # Bookmark med_match to test weak category signal without dominating
        db.add(Bookmark(user_id=cse_user.id, announcement_id=med_match.id))
        db.commit()

        ctx = {
            "inst_id": str(inst.id),
            "cse_user_id": str(cse_user.id),
            "empty_user_id": str(empty_user.id),
            "high_id": str(high_match.id),
            "med_id": str(med_match.id),
            "ece_id": str(ece_only.id),
            "expired_id": str(expired_ann.id),
            "personal_id": str(other_personal.id),
            "end_only_id": str(end_only.id),
        }

    client = TestClient(app)
    yield client, settings, ctx


def _login(client: TestClient, settings: Settings, user_id: str, inst_id: str) -> None:
    cookie = sign_payload({"user_id": user_id, "institution_id": inst_id, "session_version": 1}, settings.secret_key)
    client.cookies.set(SESSION_COOKIE_NAME, cookie)


def test_recommendations_require_authentication(rec_env) -> None:
    client, _, _ = rec_env
    assert client.get("/api/v1/recommendations").status_code == 401
    assert client.get("/api/v1/recommendations/next-moves").status_code == 401


def test_recommendations_eligibility_scoring_reasons_and_next_moves(rec_env) -> None:
    client, settings, ctx = rec_env
    _login(client, settings, ctx["cse_user_id"], ctx["inst_id"])

    resp = client.get("/api/v1/recommendations")
    assert resp.status_code == 200
    data = resp.json()
    items = data["items"]
    returned_ids = [i["announcement"]["id"] for i in items]

    # Excluded: ineligible ECE COHORT, expired application, other user's PERSONAL
    assert ctx["ece_id"] not in returned_ids
    assert ctx["expired_id"] not in returned_ids
    assert ctx["personal_id"] not in returned_ids

    # Ranked: high_match > med_match > end_only
    assert returned_ids[0] == ctx["high_id"]
    assert returned_ids.index(ctx["med_id"]) < returned_ids.index(ctx["end_only_id"])

    # Score bounds & evidence-based reasons
    for entry in items:
        assert 0.0 <= entry["relevance_score"] <= 100.0
        assert len(entry["reasons"]) >= 1
        assert "user_id" not in entry["announcement"]

    top = items[0]
    assert any("CSE" in r for r in top["reasons"])
    assert any("deadline" in r.lower() for r in top["reasons"])

    # end_only must NOT receive deadline/event urgency reasons
    end_entry = next(i for i in items if i["announcement"]["id"] == ctx["end_only_id"])
    assert not any("deadline" in r.lower() for r in end_entry["reasons"])

    # Deterministic repeat call
    resp2 = client.get("/api/v1/recommendations").json()
    assert [i["announcement"]["id"] for i in resp2["items"]] == returned_ids

    # Next Moves
    nm = client.get("/api/v1/recommendations/next-moves", params={"limit": 2})
    assert nm.status_code == 200
    nm_data = nm.json()
    assert len(nm_data) == 2
    assert nm_data[0]["announcement"]["id"] == ctx["high_id"]
    assert nm_data[0]["action_label"] == "Apply before deadline"


def test_recommendations_handle_missing_profile_and_empty_preferences_gracefully(rec_env) -> None:
    client, settings, ctx = rec_env
    _login(client, settings, ctx["empty_user_id"], ctx["inst_id"])

    resp = client.get("/api/v1/recommendations")
    assert resp.status_code == 200
    items = resp.json()["items"]
    returned_ids = {i["announcement"]["id"] for i in items}
    # Only PUBLIC non-expired items returned (COHORT fails closed without profile)
    assert ctx["high_id"] not in returned_ids
    assert ctx["med_id"] in returned_ids
    assert all(len(i["reasons"]) >= 1 for i in items)


def test_scoring_bounds_dedup_and_workshop_past_deadline_still_upcoming() -> None:
    from datetime import UTC, datetime

    from app.modules.bookmarks_personalization.recommendations import (
        _passes_hard_eligibility,
        score_announcement,
    )

    now = datetime.now(UTC)
    profile = UserProfile(
        branch="CSE",
        graduation_year=2027,
        semester=6,
        skills_json=["Python", "Kubernetes", "Terraform", "Docker", "Go"],
        career_goals="Backend systems architecture and distributed cloud engineering",
        preferences_json={
            "preferred_categories": ["internships_placements"],
            "opportunity_interests": ["Backend systems", "Cloud", "Open Source"],
            "technology_interests": ["Python", "Kubernetes"],
            "career_domains": ["Software Engineering"],
            "learning_interests": ["Distributed Systems"],
        },
    )
    ann = Announcement(
        institution_id="00000000-0000-0000-0000-000000000001",
        canonical_fingerprint="max-score-test",
        title="Backend systems Cloud Python Kubernetes Terraform Docker Go internship",
        description="Distributed cloud engineering software engineering open source",
        category="internships_placements",
        tags_json=["python", "cloud", "backend"],
        branches_json=["CSE"],
        years_json=[2027],
        semesters_json=[6],
        deadline_at=now + timedelta(days=1),
        published_at=now,
        visibility="PUBLIC",
        publication_status="published",
    )
    sc, _, matched = score_announcement(
        announcement=ann,
        profile=profile,
        bookmarked_categories={"internships_placements"},
        is_already_bookmarked=False,
        now=now,
    )
    assert 0.0 <= sc <= 100.0
    # Multi-word interest "Backend systems" must prevent double-counting "backend" and "systems" as career tokens
    assert "career:backend" not in matched
    assert "career:systems" not in matched

    # Upcoming workshop whose early registration deadline passed must remain eligible
    upcoming_workshop = Announcement(
        institution_id="00000000-0000-0000-0000-000000000001",
        canonical_fingerprint="workshop-past-dl",
        title="Systems Workshop",
        category="workshops_events",
        deadline_at=now - timedelta(days=1),
        start_at=now + timedelta(days=3),
        visibility="PUBLIC",
        publication_status="published",
    )
    assert _passes_hard_eligibility(upcoming_workshop, profile, now) is True

    # Expired internship without upcoming start must be excluded
    expired_internship = Announcement(
        institution_id="00000000-0000-0000-0000-000000000001",
        canonical_fingerprint="intern-past-dl",
        title="Expired Internship",
        category="internships_placements",
        deadline_at=now - timedelta(days=1),
        start_at=now + timedelta(days=30),
        visibility="PUBLIC",
        publication_status="published",
    )
    assert _passes_hard_eligibility(expired_internship, profile, now) is False
