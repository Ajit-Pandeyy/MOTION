# MOTION — Phase 4.5.4.1 & 4.5.4.2: Intelligence Refinement, Visibility Simplification & Personalized Feed Report

**Date:** 2026-12-15  
**Status:** Completed; Phase 4.5.4.3, Phase 4.5.5, and Phase 5 have **not** been started.

---

## 1. Identified Root Causes
Auditing the local PostgreSQL database (`17` candidates, `18` announcements, `13 PUBLIC`, `5 COHORT`) and the deterministic extraction + moderation code revealed four root causes:
1. **Unintended `COHORT` Visibility Restriction:** `DeterministicFallbackExtractor` scanned the entire email body for branch names (`CSE`, `CSE-DS`, `B.Tech`), causing student achievements and department-organized events to populate `branches`. `AdminModerationPage.tsx` then auto-defaulted `visibility` to `"COHORT"` whenever `branches.length > 0`, hiding ordinary campus announcements (including 2 `student_achievements` and 1 hackathon) from unverified or other-branch students.
2. **Event Mode False Positives:** `_detect_mode()` checked `"hybrid" in lower`, matching `#BuildHybridAI` in event titles.
3. **Unranked All Updates Feed:** `/announcements` defaulted to an unranked chronological `All Published` view rather than a personalized `For Me` feed.
4. **Misleading Action Labels & Ineligible `Next Moves`:** `get_next_moves()` could surface `PUBLIC` opportunities with explicit branch restrictions to an ineligible student, and labeled upcoming events with closed registrations as `"Register for upcoming event"`.

---

## 2. Before-and-After Behaviour
| Area | Before | After |
|---|---|---|
| **Event Mode (`#BuildHybridAI`)** | `"hybrid"` (substring match) | `None` unless explicit participation mode phrase (`hybrid mode`, `online and in-person`) |
| **Eligibility Extraction** | Scanned entire body (including `"Department of CSE"` & achievements) | Extracted only from explicit eligibility/target lines (`ELIGIBILITY_CUE_RE` excluding `ORGANIZER_LINE_RE`); `[]` for `student_achievements` |
| **Moderation Visibility Default** | Auto-selected `COHORT` if `branches.length > 0` | Defaults to `PUBLIC` with clear explanation separating `PUBLIC` discovery vs. `COHORT` restriction |
| **All Updates (`/announcements`)** | Chronological `All Published` / `Upcoming Only` | `For Me` (default, relevance-ranked with reasons), `All Campus`, and `Upcoming Only` |
| **Next Moves** | Included `PUBLIC` branch-restricted items; `"Register for upcoming event"` on closed reg | Excludes explicitly ineligible items; labels closed-reg upcoming events `"Event upcoming (registration closed)"` |

---

## 3. Visibility and Eligibility Architecture
- **`PUBLIC`:** Discoverable by all approved users in the institution (never anonymous internet). Listed `branches` act as informational/prioritization metadata without hiding the announcement.
- **`COHORT`:** Strictly restricted to students with admin-verified `cohort_verified=True` and matching branch/year/semester. Reserved for genuinely restricted academic/placement communications.
- **`PERSONAL`:** Strictly private to the owner (`owner_user_id`); `personal_only` and `private_student_notice` candidates remain blocked from `PUBLIC` and `COHORT`.

---

## 4. Updated Extraction Semantics ([llm_adapter.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/classification_extraction/llm_adapter.py))
- `_detect_mode()` uses explicit regexes (`MODE_HYBRID_RE`, `MODE_OFFLINE_RE`, `MODE_ONLINE_RE`), avoiding title substrings and registration URLs.
- `_extract_explicit_eligibility()` returns `([], [])` for `student_achievements` and otherwise inspects only lines matching `ELIGIBILITY_CUE_RE` (ignoring `ORGANIZER_LINE_RE`), preserving `EXPLICIT_BRANCH_PATTERNS` order.

---

## 5. Personalized Feed & Category Browsing Behaviour
- **`All Updates` ([DashboardPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/DashboardPage.tsx)):**
  - **For Me** (default): calls `GET /api/v1/recommendations` (`fetchRecommendationsFeed`) with `q`, `category`, and pagination, displaying relevance-ranked announcements and explanation text.
  - **All Campus**: calls `GET /api/v1/announcements` with `sort` (`newest` / `deadline_asc`) including historical announcements.
  - **Upcoming Only**: calls `GET /api/v1/announcements?upcoming_only=true`.
- **`Discover` Category Pages (`/discover/*`):** Unchanged — each category route shows all accessible published announcements in that category regardless of personal preferences.

---

## 6. Recommendation Engine Changes ([recommendations.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/bookmarks_personalization/recommendations.py))
- Added `q` search support to `RecommendationService.get_recommendations()` and `GET /api/v1/recommendations`.
- Updated `get_next_moves()` to filter out explicitly ineligible `PUBLIC` opportunities (`branches_json`/`years_json`/`semesters_json` mismatch against student profile) and to label upcoming events with `deadline_at < now` as `"Event upcoming (registration closed)"`.

---

## 7. Real-Data Validation Results
- Ran read-only extraction across all 11 `.msg` samples in `SDP/sample_emails/real_emails/` (`LLM_PROVIDER=none`, no bodies or PII logged, no existing DB records altered):
  - Sample 1 (13-hackathon digest): 13 `hackathons_competitions` announcements, `branches=[]`.
  - Sample 2 (APL 5.0): `workshops_events`, `mode=None`, `branches=[]`.
  - Samples 3 & 4 (student achievements): `student_achievements`, `branches=[]`.
  - Sample 5 (`#BuildHybridAI`): `hackathons_competitions`, `mode=None`, `branches=[]`.
  - Sample 6 (makeathon/hackathon): `hackathons_competitions`, `mode='offline'`, `branches=[]`.
  - Samples 8 & 9: `academic` and `notices_administration`, `branches=[]`.
- Verified `/announcements` (`For Me`, `All Campus`, `Upcoming Only`) and `/discover/hackathons` in light and dark themes via Playwright browser verification.

---

## 8. Files Modified and Migrations
- **Migrations:** None required (Alembic remains at `0006_manual_import_batches`).
- **Backend:** [llm_adapter.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/classification_extraction/llm_adapter.py), [recommendations.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/bookmarks_personalization/recommendations.py), [recommendations_router.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/bookmarks_personalization/recommendations_router.py), [test_phase4_5_4_1_refinement.py](file:///Users/ajterminator45/Desktop/MOTION/backend/tests/test_phase4_5_4_1_refinement.py).
- **Frontend:** [AdminModerationPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/admin/AdminModerationPage.tsx), [recommendations.ts](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/api/recommendations.ts), [DashboardPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/DashboardPage.tsx), [App.test.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/App.test.tsx).

---

## 9. Complete Test, Lint & Build Results
- **Backend Ruff (`cd backend && .venv/bin/ruff check app tests`)**: `All checks passed!`
- **Backend Pytest (`cd backend && .venv/bin/pytest -v`)**: **53 passed, 0 failed, 0 skipped**
- **Frontend Vitest (`cd frontend && npm test`)**: **15 passed, 0 failed, 0 skipped**
- **Frontend TypeScript (`cd frontend && npx tsc -b`) & Vite Build (`cd frontend && npm run build`)**: Passed (`dist/` built in `1.53s`).

---

## 10. Remaining Limitations & Existing Announcements Requiring Manual Correction
- Existing already-published `COHORT` announcements in the local DB (`bb3c53c2`, `5857668a` student achievements, and `91b0551a` hackathon) were intentionally left unmodified per audit instructions; an administrator can update their visibility to `PUBLIC` via `/admin/announcements` or `PATCH /api/v1/admin/announcements/{id}` if desired.
- Poster image extraction, attachment storage, and OCR remain out of scope for this milestone.
