# MOTION — Phase 3.6 Quality Hardening Report

**Date:** 2026-12-14  
**Scope:** Intelligence semantics, `REAL-02` (APL 5.0) & 27-sample dataset audit, PII/visibility hardening, and Announcement Data Model gap analysis (no DB migrations applied).

---

## 1. Verified Defects & Root Causes

| Defect | Affected Samples | Root Cause | Fix Applied |
|---|---|---|---|
| **False-positive branch extraction (`IT`, `AI`)** | `REAL-02`, `REAL-08`, `REAL-10` | `BRANCH_KEYWORDS` used `re.IGNORECASE`, matching English `"LIVE IT!"` / `"IT'S"` as `IT`, `"ABES-AI"` and `"AI-Driven"` as `AI`. | Replaced with `EXPLICIT_BRANCH_PATTERNS` requiring case-sensitive uppercase or explicit academic/department context (`CSE/IT`, `Department of ...`). |
| **Event dates conflated with `deadline_at`** | `REAL-02`, `REAL-06`, `REAL-07`, `REAL-11` | `_extract_deadline()` fell back to matching *any* date in the email body when no deadline keyword existed, turning `14th–18th December 2026` into `deadline_at=2026-12-18`. | Replaced with `_extract_dates_and_deadline()`: `deadline_at` is populated **only** on explicit deadline cues (`deadline`, `last date`, `closes`, `apply by`, `submit by`, `due on/by`, `register by`); `start_at`/`end_at` capture event dates and ranges (`14th–18th December 2026`). |
| **Public organizer contacts flagged as PII** | `REAL-02`, `REAL-08`, `REAL-09` | `redact_pii()` blindly flagged any 10-digit phone number, even in `"For event-related queries, feel free to contact:"` blocks. | Added `PUBLIC_ORGANIZER_CUE_RE` window in `redact_pii()` for non-personal announcements (`public_organizer_contact_preserved`), while keeping student roll numbers and personal contacts strictly redacted. |

---

## 2. Before / After Results (`REAL-02` & Dataset Highlights)

| Sample | Field | Before (Phase 3.5) | After (Phase 3.6) |
|---|---|---|---|
| `REAL-02` (APL 5.0) | `branches` | `['IT']` | `[]` (unspecified) |
| `REAL-02` (APL 5.0) | `start_at` / `end_at` / `deadline_at` | `None` / `None` / `2026-12-18` | `2026-12-14` / `2026-12-18` / `None` |
| `REAL-02` (APL 5.0) | `privacy_flags` | `['pii_phone_redacted']` | `['public_organizer_contact_preserved']` |
| `REAL-06` (MAKEATHON 9.0) | `start_at` / `end_at` / `deadline_at` | `None` / `None` / `2027-01-31` | `2027-01-30` / `2027-01-31` / `None` |
| `REAL-08` (ABES-AI) | `branches` | `['CSE', 'AI', 'B.Tech']` | `['CSE', 'B.Tech']` |
| `REAL-10` (Alumni Talk) | `branches` | `['AI']` | `['MCA', 'BCA']` |
| `REAL-11` (Expert Talk) | `start_at` / `deadline_at` | `None` / `2026-12-10` | `2026-12-10` / `None` |

---

## 3. Announcement Data Model Gap Analysis (No Migration Applied)

Inspected `AnnouncementCandidate`, `Announcement` (SQLAlchemy), and `ExtractedAnnouncementItem` (Pydantic):

- **Adequately Supported Today:** `category`, `subcategory` (in ORM + pending `0002_subcategory`), `tags_json`, `start_at`, `end_at`, `deadline_at`, `timing_raw_text`, `branches_json`, `years_json`, `semesters_json`, `organizer`, `registration_url`, `visibility`, `publication_status`, and `announcement_sources` provenance.
- **Identified Gaps (Proposed for Future Additive Migration After Approval):**
  1. **Typed Deadlines:** Currently a single `deadline_at` column represents registration, application, and submission deadlines. **Proposed:** add optional `deadline_type: String(32)` (`registration` | `application` | `submission`) or separate `application_url` if a post links both an info page and a direct form (`REAL-05` has both Devfolio overview and website).
  2. **Public Organizer Contact:** Currently organizer phone/email resides only in `description`. **Proposed:** optional `organizer_contact_json: JSON` (nullable) on `AnnouncementCandidate` and `Announcement` to store verified public organizer contact info separately from private `source_messages`.
  3. **Backward Compatibility:** All proposed columns are nullable/additive; existing `deadline_at`, `registration_url`, and API contracts remain intact. **No database migration was created or applied in Phase 3.6.**

---

## 4. Verification Summary
- **Backend (`pytest -v`):** **27 passed, 1 skipped** (`test_postgres_skip_locked_concurrent_workers_and_retries` skipped while local PostgreSQL container was stopped; all 5 new Phase 3.6 regression tests in `test_phase3_6_quality_hardening.py` passed).
- **Backend Lint (`ruff check app tests`):** **All checks passed** (0 errors).
- **Frontend (`npm test` & `npm run build`):** **7 passed**, `tsc -b && vite build` succeeded cleanly.
- **Local Evaluation Viewer:** Regenerated `SDP/sample_emails/normalized_real/eval_viewer.html` with `start_at`, `end_at`, `deadline_at`, and `branches` fields.
