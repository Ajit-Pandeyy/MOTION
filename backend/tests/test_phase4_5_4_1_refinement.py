from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.modules.announcements_moderation.models import Announcement
from app.modules.bookmarks_personalization.recommendations import RecommendationService
from app.modules.classification_extraction.llm_adapter import DeterministicFallbackExtractor
from app.modules.users_institutions.models import Institution, User, UserProfile


def test_deterministic_extraction_mode_category_and_eligibility_fixes() -> None:
    extractor = DeterministicFallbackExtractor()

    # 1. #BuildHybridAI title + Google Forms URL must NOT become mode="hybrid" or "online"
    res1 = extractor.extract(
        subject="Google #BuildHybridAI Hackathon",
        redacted_text=(
            "Join Google #BuildHybridAI Hackathon!\n"
            "Register at https://forms.gle/example123\n"
            "Deadline: 2027-01-20"
        ),
        sender_name="Google Developer Group",
        urls=["https://forms.gle/example123"],
        institution_timezone="Asia/Kolkata",
    )
    item1 = res1.output.announcements[0]
    assert item1.category == "hackathons_competitions"
    assert item1.mode is None
    assert item1.branches == []

    # 2. Student achievement mentioning Department of CSE and paid internship -> student_achievements + branches=[]
    res2 = extractor.extract(
        subject="Student Achievement: Congratulations to Ananya",
        redacted_text=(
            "The Department of CSE proudly congratulates Ananya (4th year CSE-DS) "
            "who secured a paid internship at Acme Corp."
        ),
        sender_name="ABES Notices",
        urls=[],
        institution_timezone="Asia/Kolkata",
    )
    item2 = res2.output.announcements[0]
    assert item2.category == "student_achievements"
    assert item2.branches == []

    # 3. Organizer department != eligibility restriction, whereas explicit eligibility line IS extracted
    res3 = extractor.extract(
        subject="Cloud Systems Workshop",
        redacted_text=(
            "Organized by Department of ECE\n"
            "Venue: Central Auditorium\n"
            "Eligibility: Open to CSE and IT 6th semester students only."
        ),
        sender_name="ECE Dept",
        urls=[],
        institution_timezone="Asia/Kolkata",
    )
    item3 = res3.output.announcements[0]
    assert item3.category == "workshops_events"
    assert item3.mode == "offline"
    assert item3.branches == ["CSE", "IT"]
    assert item3.semesters == [6]


def test_next_moves_excludes_ineligible_and_labels_closed_registration_workshop() -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    now = datetime.now(UTC)
    with SessionLocal() as db:
        inst = Institution(name="ABES", slug="abes", domain="abes.ac.in", timezone="Asia/Kolkata", settings_json={})
        db.add(inst)
        db.flush()

        cse_student = User(
            institution_id=inst.id,
            email="cse@abes.ac.in",
            display_name="CSE Student",
            role="student",
            account_status="approved",
            is_active=True,
        )
        db.add(cse_student)
        db.flush()
        db.add(UserProfile(user_id=cse_student.id, branch="CSE", cohort_verified=True, interests_json=[]))

        # PUBLIC announcement explicitly restricted to ECE only -> discoverable, NOT actionable in Next Moves for CSE
        ece_public = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="ref-ece-pub",
            title="ECE Core VLSI Internship",
            category="internships_placements",
            branches_json=["ECE"],
            deadline_at=now + timedelta(days=2),
            visibility="PUBLIC",
            publication_status="published",
            published_at=now,
        )
        # Upcoming workshop whose early registration deadline has closed -> accurate label
        closed_reg_workshop = Announcement(
            institution_id=inst.id,
            canonical_fingerprint="ref-closed-ws",
            title="Campus Robotics Showcase",
            category="workshops_events",
            deadline_at=now - timedelta(days=1),
            start_at=now + timedelta(days=2),
            visibility="PUBLIC",
            publication_status="published",
            published_at=now - timedelta(days=3),
        )
        db.add_all([ece_public, closed_reg_workshop])
        db.commit()

        user_obj = db.scalar(select(User).where(User.email == "cse@abes.ac.in"))
        assert user_obj is not None
        moves = RecommendationService().get_next_moves(db, user_obj, limit=5)
        move_titles = [m.announcement.title for m in moves]
        assert "ECE Core VLSI Internship" not in move_titles
        assert "Campus Robotics Showcase" in move_titles
        ws_move = next(m for m in moves if m.announcement.title == "Campus Robotics Showcase")
        assert ws_move.action_label == "Event upcoming (registration closed)"
