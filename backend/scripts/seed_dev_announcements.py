"""Idempotent synthetic development seed script for MOTION.

Seeds 12 synthetic canonical announcements across all 8 primary categories
into the local development PostgreSQL database. Never uses real student emails
or PERSONAL announcements in the shared feed.
"""

import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.modules.announcements_moderation.models import Announcement
from app.modules.users_institutions.models import Institution


def _fp(slug: str) -> str:
    return hashlib.sha256(f"dev-seed:{slug}".encode()).hexdigest()


def seed_development_data(db: Session) -> tuple[int, int]:
    """Insert synthetic institution and 12 announcements idempotently. Returns (created, skipped)."""
    settings = get_settings()
    if settings.app_env == "production":
        raise RuntimeError("Refusing to run synthetic dev seed in production environment.")

    inst = db.scalar(select(Institution).where(Institution.slug == "dev-institute"))
    if inst is None:
        inst = Institution(
            name="MOTION Demo Institute of Technology",
            slug="dev-institute",
            domain="demo.college.edu",
            timezone="Asia/Kolkata",
            settings_json={},
        )
        db.add(inst)
        db.flush()

    now = datetime.now(UTC)

    records = [
        {
            "slug": "syn-hack-spring-2027",
            "title": "Spring Buildathon 2027 — 36-Hour Campus Hackathon",
            "description": (
                "Inter-departmental 36-hour hackathon focused on AI systems, developer tools, "
                "and campus sustainability. Teams of 2–4 members."
            ),
            "organizer": "Innovation & Coding Council",
            "category": "hackathons_competitions",
            "subcategory": "hackathon",
            "registration_url": "https://events.demo.college.edu/spring-buildathon",
            "start_at": now + timedelta(days=25),
            "end_at": now + timedelta(days=27),
            "deadline_at": now + timedelta(days=14),
            "timing_raw_text": "Registration closes in 14 days",
            "location": "Central Auditorium",
            "mode": "offline",
            "eligibility_text": "Open to all undergraduate and postgraduate students",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["hackathon", "offline", "teams"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(hours=3),
        },
        {
            "slug": "syn-intern-cloud-2027",
            "title": "Summer Engineering Internship — Nimbus Cloud Systems",
            "description": (
                "6-month / summer software engineering internship for pre-final year students. "
                "Online assessment followed by two technical interviews."
            ),
            "organizer": "Training & Placement Cell",
            "category": "internships_placements",
            "subcategory": "internship_drive",
            "registration_url": "https://placements.demo.college.edu/nimbus-2027",
            "start_at": None,
            "end_at": None,
            "deadline_at": now + timedelta(days=10),
            "timing_raw_text": "Apply within 10 days",
            "location": "Remote / Bengaluru",
            "mode": "hybrid",
            "eligibility_text": "B.Tech CSE & ECE, Batch 2027 (6th semester)",
            "branches_json": ["CSE", "ECE"],
            "years_json": [2027],
            "semesters_json": [6],
            "tags_json": ["internship", "cloud", "cse", "ece"],
            "visibility": "COHORT",
            "published_at": now - timedelta(hours=6),
        },
        {
            "slug": "syn-intern-all-branches",
            "title": "Product Analyst Internship Program — FinLedger",
            "description": ("Open summer analyst internship for data-oriented students across engineering branches."),
            "organizer": "Career Development Office",
            "category": "internships_placements",
            "subcategory": "internship_drive",
            "registration_url": "https://placements.demo.college.edu/finledger",
            "start_at": None,
            "end_at": None,
            "deadline_at": now + timedelta(days=8),
            "timing_raw_text": None,
            "location": "Hybrid",
            "mode": "hybrid",
            "eligibility_text": "All B.Tech & MCA students",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["internship", "analytics"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(hours=10),
        },
        {
            "slug": "syn-oss-gsoc-clinic",
            "title": "Open Source & GSoC 2027 Proposal Mentorship Clinic",
            "description": (
                "Weekly mentorship sessions covering organization selection, upstream pull requests, "
                "and proposal reviews with past student contributors."
            ),
            "organizer": "Open Source Guild",
            "category": "career_opportunities",
            "subcategory": "open_source",
            "registration_url": "https://oss.demo.college.edu/gsoc-clinic",
            "start_at": now + timedelta(days=5),
            "end_at": None,
            "deadline_at": now + timedelta(days=16),
            "timing_raw_text": None,
            "location": "Online (Teams)",
            "mode": "online",
            "eligibility_text": "Open to all students interested in open source",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["open_source", "gsoc", "mentorship"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=1),
        },
        {
            "slug": "syn-achievement-icpc",
            "title": "Team ByteCraft Qualifies for ICPC Asia West Regional Finals",
            "description": (
                "Congratulations to Team ByteCraft for placing in the top 5 at the regional "
                "qualifier and advancing to the Asia West Regional Finals."
            ),
            "organizer": "Department of Computer Science",
            "category": "student_achievements",
            "subcategory": "competition_win",
            "registration_url": None,
            "start_at": None,
            "end_at": None,
            "deadline_at": None,
            "timing_raw_text": None,
            "location": None,
            "mode": None,
            "eligibility_text": "Institutional recognition",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["achievement", "icpc", "competitive_programming"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=1, hours=4),
        },
        {
            "slug": "syn-workshop-k8s",
            "title": "Hands-On Containerization & Kubernetes Workshop",
            "description": (
                "Practical 3-hour lab covering Docker images, pod scheduling, and local cluster debugging."
            ),
            "organizer": "Cloud Computing Chapter",
            "category": "workshops_events",
            "subcategory": "workshop",
            "registration_url": "https://clubs.demo.college.edu/k8s-lab",
            "start_at": now + timedelta(days=4),
            "end_at": now + timedelta(days=4, hours=3),
            "deadline_at": now + timedelta(days=3),
            "timing_raw_text": None,
            "location": "Seminar Hall B",
            "mode": "offline",
            "eligibility_text": "All B.Tech students",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["workshop", "kubernetes", "offline"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=2),
        },
        {
            "slug": "syn-academic-exam-schedule",
            "title": "End-Semester Practical & Viva Examination Schedule",
            "description": (
                "Published lab batch allocations and reporting guidelines for odd-semester practical exams."
            ),
            "organizer": "Office of Academic Affairs",
            "category": "academic",
            "subcategory": "exam_schedule",
            "registration_url": None,
            "start_at": now + timedelta(days=6),
            "end_at": now + timedelta(days=12),
            "deadline_at": None,
            "timing_raw_text": None,
            "location": "Academic Block A & B",
            "mode": "offline",
            "eligibility_text": "All undergraduate students",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["academic", "exams", "timetable"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=2, hours=5),
        },
        {
            "slug": "syn-academic-ece-cohort",
            "title": "VLSI Design Lab — 4th Semester Batch Allocation",
            "description": "Updated hardware lab slots for 2nd-year B.Tech ECE students.",
            "organizer": "Department of ECE",
            "category": "academic",
            "subcategory": "seating_plan",
            "registration_url": None,
            "start_at": now + timedelta(days=2),
            "end_at": None,
            "deadline_at": None,
            "timing_raw_text": None,
            "location": "ECE Block Lab 3",
            "mode": "offline",
            "eligibility_text": "B.Tech ECE Batch 2028 (4th semester)",
            "branches_json": ["ECE"],
            "years_json": [2028],
            "semesters_json": [4],
            "tags_json": ["academic", "ece", "vlsi"],
            "visibility": "COHORT",
            "published_at": now - timedelta(days=3),
        },
        {
            "slug": "syn-notice-winter-hours",
            "title": "Library & Administrative Office Winter Break Hours",
            "description": (
                "Central Library reading hall remains open 9:00 AM–6:00 PM; administrative counters "
                "observe adjusted winter break hours."
            ),
            "organizer": "Office of Registrar",
            "category": "notices_administration",
            "subcategory": "circular",
            "registration_url": None,
            "start_at": None,
            "end_at": None,
            "deadline_at": None,
            "timing_raw_text": None,
            "location": "Main Campus",
            "mode": "offline",
            "eligibility_text": "All students and staff",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["circular", "library", "campus"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=3, hours=6),
        },
        {
            "slug": "syn-misc-shuttle-update",
            "title": "Weekend Campus-to-Metro Shuttle Timing Update",
            "description": (
                "Shuttle service operates every 45 minutes between Main Gate and Metro Station on weekends."
            ),
            "organizer": "Campus Transport Desk",
            "category": "miscellaneous",
            "subcategory": "campus_transport",
            "registration_url": None,
            "start_at": None,
            "end_at": None,
            "deadline_at": None,
            "timing_raw_text": None,
            "location": "Main Gate",
            "mode": "offline",
            "eligibility_text": "Hostel & day-scholar students",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["transport", "weekend"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=4),
        },
        {
            "slug": "syn-expired-fellowship",
            "title": "Autumn Systems Research Fellowship (Closed)",
            "description": "Applications for the Autumn Systems Research cohort have closed.",
            "organizer": "Research & Innovation Cell",
            "category": "career_opportunities",
            "subcategory": "research",
            "registration_url": "https://research.demo.college.edu/autumn",
            "start_at": now - timedelta(days=20),
            "end_at": now - timedelta(days=10),
            "deadline_at": now - timedelta(days=25),
            "timing_raw_text": "Closed",
            "location": "Online",
            "mode": "online",
            "eligibility_text": "Undergraduate students",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["research", "fellowship"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=30),
        },
        {
            "slug": "syn-event-ongoing-no-deadline",
            "title": "Annual Campus Sports Meet — Open Track & Field Schedule",
            "description": "Five-day inter-department sports meet at the main sports complex. No prior form deadline.",
            "organizer": "Sports Council",
            "category": "workshops_events",
            "subcategory": "campus_sports",
            "registration_url": None,
            "start_at": now - timedelta(days=1),
            "end_at": now + timedelta(days=3),
            "deadline_at": None,
            "timing_raw_text": "Ongoing this week",
            "location": "Sports Complex",
            "mode": "offline",
            "eligibility_text": "All students",
            "branches_json": [],
            "years_json": [],
            "semesters_json": [],
            "tags_json": ["sports", "campus"],
            "visibility": "PUBLIC",
            "published_at": now - timedelta(days=2, hours=2),
        },
    ]

    created = 0
    skipped = 0
    for rec in records:
        fp = _fp(rec["slug"])
        existing = db.scalar(
            select(Announcement).where(
                Announcement.institution_id == inst.id,
                Announcement.canonical_fingerprint == fp,
            )
        )
        if existing is not None:
            skipped += 1
            continue

        db.add(
            Announcement(
                institution_id=inst.id,
                owner_user_id=None,
                canonical_fingerprint=fp,
                title=rec["title"],
                description=rec["description"],
                organizer=rec["organizer"],
                category=rec["category"],
                subcategory=rec["subcategory"],
                registration_url=rec["registration_url"],
                start_at=rec["start_at"],
                end_at=rec["end_at"],
                deadline_at=rec["deadline_at"],
                timing_raw_text=rec["timing_raw_text"],
                location=rec["location"],
                mode=rec["mode"],
                eligibility_text=rec["eligibility_text"],
                branches_json=rec["branches_json"],
                years_json=rec["years_json"],
                semesters_json=rec["semesters_json"],
                tags_json=rec["tags_json"],
                visibility=rec["visibility"],
                publication_status="published",
                published_at=rec["published_at"],
            )
        )
        created += 1

    db.commit()
    return created, skipped


if __name__ == "__main__":
    session_factory = get_session_factory()
    with session_factory() as db:
        created_count, skipped_count = seed_development_data(db)
        print(f"Dev seed complete: created={created_count}, skipped={skipped_count}")
