from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.database import Base
from app.modules.announcements_moderation.models import Announcement, AnnouncementSource
from app.modules.background_jobs.queue import claim_next_job, complete_job, enqueue_job, fail_job
from app.modules.classification_extraction.llm_adapter import (
    DeterministicFallbackExtractor,
    MockLLMAdapter,
    get_llm_adapter,
)
from app.modules.classification_extraction.models import AnnouncementCandidate, ExtractionRun
from app.modules.classification_extraction.pipeline import IntelligencePipelineService
from app.modules.email_normalization.service import canonicalize_url, normalize_email
from app.modules.ingestion_sync.models import SourceMessage
from app.modules.mail_connections.models import MailConnection
from app.modules.users_institutions.models import Institution, User
from app.modules.validation_privacy.service import redact_pii


@pytest.fixture
def phase3_db(tmp_path):
    db_file = tmp_path / "test_phase3.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with SessionLocal() as db:
        inst = Institution(
            name="Test Tech",
            slug="test-tech",
            domain="college.edu",
            timezone="Asia/Kolkata",
            settings_json={"sender_filter": {"trusted_domains": ["college.edu"]}},
        )
        db.add(inst)
        db.flush()
        user = User(
            institution_id=inst.id,
            email="student@college.edu",
            display_name="Pilot Student",
            role="student",
            is_active=True,
        )
        db.add(user)
        db.flush()
        conn = MailConnection(
            user_id=user.id,
            institution_id=inst.id,
            provider="microsoft_graph",
            mailbox_email="student@college.edu",
            status="connected",
        )
        db.add(conn)
        db.commit()
        yield db, inst, user, conn


def test_html_normalization_and_url_canonicalization() -> None:
    raw_html = """
    <html><body>
      <script>alert('xss')</script>
      <p>Join <b>Winter Hack 2026</b>!</p>
      <p>Register at https://acm.college.edu/hack/?utm_source=email&ref=tpo</p>
    </body></html>
    """
    norm = normalize_email(raw_html, subject="Winter Hack 2026")
    assert "alert" not in norm.normalized_text
    assert "Join Winter Hack 2026 !" in norm.normalized_text
    assert norm.extracted_urls == ["https://acm.college.edu/hack?ref=tpo"]
    assert canonicalize_url("https://example.com/a/?utm_medium=mail") == "https://example.com/a"


def test_pii_redaction_before_llm() -> None:
    text = "Contact john.doe@gmail.com or +91 9876543210, Roll No: BT21CSE042 for details."
    redacted, flags = redact_pii(text)
    assert "john.doe@gmail.com" not in redacted
    assert "9876543210" not in redacted
    assert "BT21CSE042" not in redacted
    assert set(flags) == {"pii_email_redacted", "pii_phone_redacted", "pii_student_id_redacted"}


def test_irrelevant_email_is_filtered_without_llm(phase3_db) -> None:
    db, inst, user, conn = phase3_db
    msg = SourceMessage(
        institution_id=inst.id,
        owner_user_id=user.id,
        mail_connection_id=conn.id,
        external_message_id="ext-filter-1",
        sender_email="alerts@external.com",
        subject="Your OTP verification code is 445566",
        received_at=datetime.now(UTC),
        raw_body_text="Use code 445566 to sign in.",
        extracted_urls_json=[],
    )
    db.add(msg)
    db.commit()

    pipeline = IntelligencePipelineService(llm_adapter=MockLLMAdapter())
    res = pipeline.process_source_message(db, msg.id)
    assert res.status == "filtered_out"
    assert res.llm_invoked is False
    assert res.candidates_created == 0
    assert db.scalar(select(ExtractionRun)) is None


def test_multi_announcement_extraction_and_deduplication(phase3_db) -> None:
    db, inst, user, conn = phase3_db
    multi_body = (
        "1. Summer Internship Drive 2027\n"
        "Eligible for B.Tech CSE 6th semester students. Apply by 2026-12-22 at https://tpo.college.edu/intern\n"
        "---\n"
        "2. Winter Hack 2026 Campus Hackathon\n"
        "24-hour offline hackathon in Main Auditorium. Deadline 2026-12-20: https://acm.college.edu/hack"
    )
    msg1 = SourceMessage(
        institution_id=inst.id,
        owner_user_id=user.id,
        mail_connection_id=conn.id,
        external_message_id="ext-multi-1",
        sender_email="tpo@college.edu",
        sender_name="TPO",
        subject="Weekly Campus Opportunities",
        received_at=datetime.now(UTC),
        raw_body_text=multi_body,
        extracted_urls_json=[],
    )
    db.add(msg1)
    db.commit()

    pipeline = IntelligencePipelineService(llm_adapter=MockLLMAdapter())
    res1 = pipeline.process_source_message(db, msg1.id)
    assert res1.status == "extracted"
    assert res1.llm_invoked is True
    assert res1.candidates_created == 2
    assert res1.announcements_linked == 2

    # Exact duplicate forwarded email should skip LLM completely
    msg2 = SourceMessage(
        institution_id=inst.id,
        owner_user_id=user.id,
        mail_connection_id=conn.id,
        external_message_id="ext-multi-2-dup",
        sender_email="friend@college.edu",
        subject="Weekly Campus Opportunities",
        received_at=datetime.now(UTC),
        raw_body_text=multi_body,
        extracted_urls_json=[],
    )
    db.add(msg2)
    db.commit()

    res2 = pipeline.process_source_message(db, msg2.id)
    assert res2.status == "duplicate_skipped"
    assert res2.llm_invoked is False

    # Verify cost tracking & provenance
    runs = db.scalars(select(ExtractionRun)).all()
    assert len(runs) == 1
    assert runs[0].provider == "mock_llm"
    assert float(runs[0].estimated_cost_usd) > 0
    assert len(db.scalars(select(Announcement)).all()) == 2
    assert len(db.scalars(select(AnnouncementSource)).all()) == 2


def test_personal_notice_remains_private_and_deterministic_fallback_works(phase3_db) -> None:
    db, inst, user, conn = phase3_db
    msg = SourceMessage(
        institution_id=inst.id,
        owner_user_id=user.id,
        mail_connection_id=conn.id,
        external_message_id="ext-personal-1",
        sender_email="library@college.edu",
        sender_name="Central Library",
        subject="Personal Notice: Library Book Due Reminder",
        received_at=datetime.now(UTC),
        raw_body_text="Your borrowed textbook is overdue on 2026-12-18. Please return it.",
        extracted_urls_json=[],
    )
    db.add(msg)
    db.commit()

    adapter = get_llm_adapter(Settings(llm_provider="none", llm_api_key=""))
    assert isinstance(adapter, DeterministicFallbackExtractor)

    pipeline = IntelligencePipelineService(llm_adapter=adapter, allow_shared_moderation=True)
    res = pipeline.process_source_message(db, msg.id)
    assert res.status == "extracted"
    assert res.llm_invoked is False

    cand = db.scalar(select(AnnouncementCandidate))
    ann = db.scalar(select(Announcement))
    assert cand is not None and cand.review_status == "private_only"
    assert "personal_notice_detected" in cand.privacy_flags_json
    assert ann is not None and ann.visibility == "PERSONAL"


def test_job_queue_idempotency_claim_and_exponential_backoff(phase3_db) -> None:
    db, _, _, _ = phase3_db
    j1 = enqueue_job(db, "process_source_message", {"source_message_id": "abc"}, idempotency_key="src:abc")
    j2 = enqueue_job(db, "process_source_message", {"source_message_id": "abc"}, idempotency_key="src:abc")
    assert j1.id == j2.id

    claimed = claim_next_job(db, worker_id="worker-test-1")
    assert claimed is not None
    assert claimed.status == "running"
    assert claimed.attempts == 1

    fail_job(db, claimed, "transient timeout", base_backoff_seconds=10)
    db.refresh(claimed)
    assert claimed.status == "pending"
    assert claimed.run_after > claimed.created_at

    # Complete job
    claimed.run_after = datetime.now(UTC)
    db.commit()
    reclaimed = claim_next_job(db, worker_id="worker-test-1")
    assert reclaimed is not None
    complete_job(db, reclaimed)
    db.refresh(reclaimed)
    assert reclaimed.status == "completed"


def test_regression_msg_null_bytes_roll_numbers_and_iso_dates() -> None:
    # 1. Null bytes from Outlook .msg subjects/bodies are stripped
    norm = normalize_email("Body\x00 text", subject="APL 5.O\x00")
    assert "\x00" not in norm.normalized_text

    # 2. 13-digit university roll numbers are redacted; ISO dates are NOT misredacted as phone numbers
    text = "Ms. X (2300321540120) achieved 1st place. Exam date: 2026-12-28."
    redacted, flags = redact_pii(text)
    assert "2300321540120" not in redacted
    assert "2026-12-28" in redacted
    assert "pii_student_id_redacted" in flags
    assert "pii_phone_redacted" not in flags


def test_regression_student_achievement_and_numbered_objectives() -> None:
    extractor = DeterministicFallbackExtractor()

    # Achievement mentioning "Paid internship Offer" must be student_achievements, not internships_placements
    ach_res = extractor.extract(
        subject="Department of CSE-DS || Student Achievement || Paid internship Offer || Ms. X",
        redacted_text="The Department is delighted to share that Ms. X secured a paid intern offer.",
        sender_name="Achievements",
        urls=[],
        institution_timezone="Asia/Kolkata",
    )
    assert ach_res.output.announcements[0].category == "student_achievements"

    # Single event with numbered objectives (without per-item URLs) must remain 1 announcement
    event_res = extractor.extract(
        subject="Post Event || ECE Department || Expert Lecture",
        redacted_text=(
            "The ECE Department organized an Expert Lecture.\n"
            "Objectives of the event:\n"
            "1. Inspire and Motivate students to build startups.\n"
            "2. Share practical lessons from industry founders."
        ),
        sender_name="Postevents",
        urls=[],
        institution_timezone="Asia/Kolkata",
    )
    assert len(event_res.output.announcements) == 1
    assert event_res.output.announcements[0].category == "workshops_events"


def test_regression_phase3_5_digest_makeathon_dates_and_forwarded_dedup() -> None:
    extractor = DeterministicFallbackExtractor()

    # 1. REAL-01 style digest with repeated thread entries deduplicates to unique URLs & inherits hackathon category
    digest_body = (
        "1. Reddit Game of the Day\nPrize Pool: $35,000\nRegistration Deadline:\n8 December 2026\n"
        "Registration:\nhttps://redditgameofday2026.devpost.com/\n"
        "2. Relate by Neo4j\nPrize Details: Refer to official page\nRegistration Deadline:\n11 December 2026\n"
        "Registration:\nhttps://relate.devpost.com/\n"
        "WHAT YOU SHOULD DO:\nExplore the hackathons.\nRegards,\nTeam\n"
        "From: Chairman\nSubject: 13 Global Hackathons\n"
        "1. Reddit Game of the Day\nPrize Pool: $35,000\nRegistration Deadline:\n8 December 2026\n"
        "Registration:\nhttps://redditgameofday2026.devpost.com/\n"
    )
    d_res = extractor.extract(
        subject="7 Global Hackathons to Explore Before 2027",
        redacted_text=digest_body,
        sender_name="IGNITE HUB",
        urls=[],
        institution_timezone="Asia/Kolkata",
    )
    assert len(d_res.output.announcements) == 2
    assert all(a.category == "hackathons_competitions" for a in d_res.output.announcements)
    assert d_res.output.announcements[0].deadline_at.strftime("%Y-%m-%d") == "2026-12-08"

    # 2. REAL-06 style makeathon is classified as hackathons_competitions
    m_res = extractor.extract(
        subject="MAKEATHON 9.0 || Official MLH Hackathon",
        redacted_text="Join MAKEATHON 9.0, a 24-hour offline event with hands-on building.",
        sender_name="IGNITE HUB",
        urls=["https://makeathon-9.devfolio.co/"],
        institution_timezone="Asia/Kolkata",
    )
    assert m_res.output.announcements[0].category == "hackathons_competitions"

    # 3. REAL-05 style deadline line takes priority over event dates; missing year is not invented
    r5_res = extractor.extract(
        subject="Hack Sprint 3.0",
        redacted_text=(
            "Hackathon Dates: 5-6 February 2027\n"
            "Registration & Idea Submission Deadline: 28 December 2026\n"
            "Register at https://hacksprint-3.devfolio.co/overview"
        ),
        sender_name="IGNITE HUB",
        urls=[],
        institution_timezone="Asia/Kolkata",
    )
    assert r5_res.output.announcements[0].deadline_at.strftime("%Y-%m-%d") == "2026-12-28"

    ambig_res = extractor.extract(
        subject="Workshop Notice",
        redacted_text="Join the workshop on 15 December (year omitted).",
        sender_name="Club",
        urls=[],
        institution_timezone="Asia/Kolkata",
    )
    assert ambig_res.output.announcements[0].deadline_at is None

    # 4. SYN-08 forwarded email produces same content_fingerprint as original
    orig = normalize_email(
        "Interested in GSoC 2027? Apply by 2026-12-30 at https://oss.college.edu/gsoc-2027",
        subject="Google Summer of Code (GSoC) 2027",
    )
    fwd = normalize_email(
        "---------- Forwarded message ---------\n"
        "From: Open Source Cell <opensource@college.edu>\n\n"
        "Interested in GSoC 2027? Apply by 2026-12-30 at https://oss.college.edu/gsoc-2027",
        subject="Fwd: Google Summer of Code (GSoC) 2027",
    )
    assert orig.content_fingerprint == fwd.content_fingerprint
