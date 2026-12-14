from datetime import UTC, datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.modules.announcements_moderation.models import Announcement
from app.modules.classification_extraction.llm_adapter import DeterministicFallbackExtractor
from app.modules.classification_extraction.models import AnnouncementCandidate
from app.modules.classification_extraction.pipeline import IntelligencePipelineService
from app.modules.email_normalization.service import normalize_email
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, User
from app.modules.validation_privacy.service import redact_pii, validate_and_apply_privacy


def test_event_end_date_is_not_treated_as_deadline_and_missing_deadline_is_null() -> None:
    extractor = DeterministicFallbackExtractor()
    apl_text = (
        "Event: APL 5.0\n"
        "Dates: 14th–18th December 2026\n"
        "Venue: ABES Cricket Ground\n"
        "Registration Link:\nhttps://docs.google.com/forms/d/e/example/viewform\n"
        "LIVE IT! Registrations accepted on first-come, first-served basis."
    )
    res = extractor.extract(
        subject="APL 5.O",
        redacted_text=apl_text,
        sender_name="What's Happening",
        urls=["https://docs.google.com/forms/d/e/example/viewform"],
        institution_timezone="Asia/Kolkata",
    )
    item = res.output.announcements[0]
    assert item.category == "workshops_events"
    assert item.subcategory == "campus_sports"
    assert item.start_at is not None and item.start_at.strftime("%Y-%m-%d") == "2026-12-14"
    assert item.end_at is not None and item.end_at.strftime("%Y-%m-%d") == "2026-12-18"
    assert item.deadline_at is None


def test_unspecified_branch_remains_empty_and_explicit_branch_is_preserved() -> None:
    extractor = DeterministicFallbackExtractor()

    # "LIVE IT!", "AI-Driven", "ABES-AI" must NOT produce IT or AI branches
    unspecified = extractor.extract(
        subject="Alumni Interaction || AI-Driven Development",
        redacted_text="LIVE IT! Join the ABES-AI session for MCA and BCA students.",
        sender_name="What's Happening",
        urls=[],
        institution_timezone="Asia/Kolkata",
    ).output.announcements[0]
    assert "IT" not in unspecified.branches
    assert "AI" not in unspecified.branches
    assert unspecified.branches == ["MCA", "BCA"]

    # Explicit CSE/IT restriction IS preserved
    explicit = extractor.extract(
        subject="Internship Drive",
        redacted_text="Eligible: B.Tech CSE/IT 6th semester students.",
        sender_name="TPO",
        urls=[],
        institution_timezone="Asia/Kolkata",
    ).output.announcements[0]
    assert "CSE" in explicit.branches
    assert "IT" in explicit.branches
    assert explicit.semesters == [6]


def test_public_organizer_contact_preserved_while_student_pii_is_redacted() -> None:
    # Public organizer contact block in an event notice
    event_text = (
        "APL 5.0 Cricket Tournament.\n"
        "For event-related queries and further information, feel free to contact:\n"
        "Ayushman Singh: 7518125101\n"
        "Raj Yadav: 6386550188"
    )
    redacted_event, event_flags = redact_pii(event_text, is_personal_notice=False)
    assert "7518125101" in redacted_event
    assert "pii_phone_redacted" not in event_flags
    assert "public_organizer_contact_preserved" in event_flags

    # Student roll number & personal contact in personal notice MUST be redacted
    personal_text = (
        "Dear Student, Attendance warning for Roll No: 2300321540120.\n"
        "Contact student.personal@gmail.com or +91 9876543210."
    )
    redacted_personal, personal_flags = redact_pii(personal_text, is_personal_notice=True)
    assert "2300321540120" not in redacted_personal
    assert "student.personal@gmail.com" not in redacted_personal
    assert "9876543210" not in redacted_personal
    assert "pii_student_id_redacted" in personal_flags
    assert "pii_email_redacted" in personal_flags
    assert "pii_phone_redacted" in personal_flags


def test_official_sender_does_not_auto_publish_publicly(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'vis.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionLocal() as db:
        inst = Institution(
            name="ABES",
            slug="abes",
            domain="abes.ac.in",
            timezone="Asia/Kolkata",
            settings_json={"sender_filter": {"trusted_domains": ["abes.ac.in"]}},
        )
        db.add(inst)
        db.flush()
        user = User(institution_id=inst.id, email="s@abes.ac.in", display_name="S", role="student", is_active=True)
        db.add(user)
        db.flush()
        conn = MailConnection(
            user_id=user.id,
            institution_id=inst.id,
            provider="microsoft_graph",
            mailbox_email="s@abes.ac.in",
            status="connected",
        )
        db.add(conn)
        db.flush()
        msg = SourceMessage(
            institution_id=inst.id,
            owner_user_id=user.id,
            mail_connection_id=conn.id,
            external_message_id="apl-vis-1",
            sender_email="whatshappening@abes.ac.in",
            subject="APL 5.O",
            received_at=datetime.now(UTC),
            raw_body_text="Dates: 14th–18th December 2026. Register at https://docs.google.com/forms/d/e/x/viewform",
            extracted_urls_json=[],
        )
        db.add(msg)
        db.commit()

        pipeline = IntelligencePipelineService(
            llm_adapter=DeterministicFallbackExtractor(),
            allow_shared_moderation=True,
        )
        pipeline.process_source_message(db, msg.id)

        cand = db.scalar(select(AnnouncementCandidate))
        ann = db.scalar(select(Announcement))
        assert cand is not None and cand.review_status == "pending"
        assert ann is not None
        assert ann.visibility == "PERSONAL"
        assert ann.publication_status == "pending_review"


def test_multi_announcement_independent_categories_and_dedup_intact() -> None:
    extractor = DeterministicFallbackExtractor()
    body = (
        "1. Hands-On Kubernetes Workshop\n"
        "Workshop on 2026-12-21. Register at https://ieee.college.edu/k8s\n"
        "---\n"
        "2. Backend Engineering Internship\n"
        "Apply by 2026-12-26 at https://tpo.college.edu/dataflow"
    )
    res = extractor.extract("Digest", body, "Student Affairs", [], "Asia/Kolkata")
    assert len(res.output.announcements) == 2
    assert res.output.announcements[0].category == "workshops_events"
    assert res.output.announcements[1].category == "internships_placements"

    # Forwarded deduplication intact
    n1 = normalize_email("Apply by 2026-12-30 at https://oss.college.edu/gsoc", subject="GSoC 2027")
    n2 = normalize_email(
        "---------- Forwarded message ---------\nFrom: OSS <oss@college.edu>\n\n"
        "Apply by 2026-12-30 at https://oss.college.edu/gsoc",
        subject="Fwd: GSoC 2027",
    )
    assert n1.content_fingerprint == n2.content_fingerprint
    assert validate_and_apply_privacy(res.output.announcements[0], "Digest", []).review_status == "private_only"
