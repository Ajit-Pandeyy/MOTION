# MOTION — Announcement Taxonomy & Classification Rules

**Date:** 2026-12-13  
**Scope:** Canonical primary categories, subcategories, secondary tags, classification rules, and schema migration proposal.

---

## 1. Canonical Primary Categories (8 Categories)

Every valid announcement must have **exactly one** primary category.

| Slug | Display Name | Scope |
|---|---|---|
| `student_achievements` | **Student Achievements** | Individual/team student victories, competition wins, internship/placement offers won by students, awards, scholarships received, publications, institutional student recognitions. |
| `hackathons_competitions` | **Hackathons & Competitions** | Hackathons, coding contests, ideathons, innovation challenges, case-study competitions, technical contests, inter-college/national challenges. |
| `internships_placements` | **Internships & Placements** | Internship openings, placement drives, campus/off-campus recruitment, company hiring notices, pre-placement talks & recruitment notices. |
| `career_opportunities` | **Career & Opportunities** | Open-source programs (GSoC, Outreachy, etc.), research opportunities, fellowships, scholarships/grants, mentorships, external learning & career-development programs. |
| `workshops_events` | **Workshops & Events** | Technical workshops, seminars, webinars, expert/guest lectures, alumni interactions, conferences, technical club events, campus/sports events, post-event recaps. |
| `academic` | **Academic** | Exam schedules, seating plans, coding assessments, results, assignments, attendance notices, academic calendars, course registrations, timetables, semester instructions. |
| `notices_administration` | **Notices & Administration** | General institutional circulars, holidays, administrative instructions, campus updates, lost-and-found/submission notices, policy updates, operational notices. |
| `miscellaneous` | **Miscellaneous** | Strict fallback **only** when a valid student-relevant announcement genuinely fits none of the 7 categories above. Never a dumping ground; irrelevant/personal emails are filtered out, not placed here. |

---

## 2. Subcategories & Secondary Tags

An announcement may have **one optional `subcategory`** and **multiple secondary `tags`**.

- **Subcategory examples:**
  - Under `career_opportunities`: `open_source`, `research`, `fellowship`, `scholarship`, `mentorship`
  - Under `workshops_events`: `expert_talk`, `alumni_interaction`, `workshop`, `post_event_recap`, `campus_sports`
  - Under `student_achievements`: `competition_win`, `internship_offer`, `placement_offer`, `publication`
  - Under `academic`: `seating_plan`, `assessment`, `exam_schedule`, `timetable`
  - Under `notices_administration`: `campus_lost_found`, `circular`, `holiday`
- **Tagging examples:** `["open_source", "gsoc"]`, `["btech", "cse_ds", "2nd_year"]`, `["mlh", "offline", "national"]`, `["ieee", "ewaste"]`.

---

## 3. Classification Rules (Enforced Across Backend & Future Frontend)
1. **Exactly one primary category** per valid announcement.
2. **Multiple secondary tags** allowed; do not invent new primary categories for unusual emails.
3. **Keep `open_source` as a subcategory/tag** under `career_opportunities` initially.
4. **Achievement vs. Opportunity:** A student winning a hackathon or receiving an internship offer (`REAL-03`, `REAL-04`) is `student_achievements`, **not** `internships_placements` or `hackathons_competitions`.
5. **Recruitment vs. Career Development:** Direct hiring/internship drives are `internships_placements`; fellowships, GSoC, research programs, and mentorships are `career_opportunities`.
6. **Academic vs. Administrative:** Seating plans, assessments, exams, and course deadlines (`REAL-08`) are `academic`; general campus circulars and lost-and-found notices (`REAL-09`) are `notices_administration`.
7. **Multi-Announcement Emails:** One email (`REAL-01` with 7 hackathons) produces multiple distinct `AnnouncementCandidate` records, each with its own category, title, URL, and deadline.
8. **Irrelevant / Personal Emails:** Filtered out or kept `PERSONAL`/`private_only`—never forced into `miscellaneous`.

---

## 4. Database Schema Inspection & Migration Proposal

### Current State (`backend/alembic/versions/20261213_0001_initial_schema.py`)
- `announcement_candidates.category` and `announcements.category` are `String(64)` (no PostgreSQL `ENUM` constraint), so the 8 new category slugs can be adopted immediately in Pydantic/application logic without breaking `0001_initial` or historical rows.
- `tags_json` (`JSON`) already exists on both tables.
- **`subcategory` column does not exist yet** on `announcement_candidates` or `announcements`.

### Proposed Non-Breaking Migration (Awaiting Approval Before Applying)
When approved for the next migration (`0002_taxonomy_subcategory`):
- Add `subcategory: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)` to both `announcement_candidates` and `announcements`.
- Backfill/map any legacy category slugs (`hackathon` → `hackathons_competitions`, `internship` → `internships_placements`, `open_source` → `career_opportunities` with `subcategory='open_source'`, `workshop`/`event` → `workshops_events`, `administrative` → `notices_administration`, `achievement` → `student_achievements`, `other` → `miscellaneous`).
- Fully reversible (`op.drop_column`) with zero data loss.
