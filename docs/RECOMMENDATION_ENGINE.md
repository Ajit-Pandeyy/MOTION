# MOTION — Personalized Recommendation & Relevance Engine (Phase 4, Milestone 4)

## 1. Architecture & Privacy Boundaries
- **Pure Backend Deterministic Scoring:** `RecommendationService` (`backend/app/modules/bookmarks_personalization/recommendations.py`) reuses `AnnouncementQueryService._load_visible_shared()` so `PUBLIC`/`COHORT`/`PERSONAL` visibility, institution tenancy, and fail-closed cohort rules are enforced in one place.
- **No Cross-User Leakage:** Only the authenticated student's own `UserProfile` (`branch`, `academic_year`, `semester`, `graduation_year`, `skills_json`, `career_goals`, `preferences_json`) and own `Bookmark` rows are evaluated. No private profile fields are returned in API responses.
- **Hard Eligibility Before Scoring:**
  1. Only `publication_status == "published"` and `visibility in ("PUBLIC", "COHORT")` (`PERSONAL` excluded from shared recommendations).
  2. Explicit branch/year/semester restrictions must match the student's profile when set (fail-closed for `COHORT`).
  3. Expired application opportunities (`deadline_at < now`) are excluded (upcoming `workshops_events` with `start_at >= now` remain eligible).

## 2. Weighted Scoring Model (0–100 Scale)

| Dimension | Max Points | Basis |
|---|---|---|
| **Interest Alignment** | `35` | Preferred category match (`+18`), deduplicated overlap across opportunity/tech/career/learning interests (`+8.5` per unique match, max `17`) |
| **Career Alignment** | `20` | Deduplicated overlap of `career_goals` + `skills` tokens against announcement content/tags (`+7` per match, max `20`) |
| **Academic Relevance** | `15` | Explicit `branch` match (`+8`) and `graduation_year` / `semester` match (`+7`); no arbitrary boost for missing fields |
| **Urgency & Freshness** | `22` | Explicit `deadline_at` proximity (`+16` <=3d, `+12` <=7d, `+8` <=14d, `+4` >14d) or upcoming `start_at` (`+10` <=7d, `+5` >7d; never `end_at`); freshness (`+6` <=3d, `+3` <=7d) |
| **Engagement Signal** | `8` | Weak signal if student has bookmarked another item in the same `category` (`+8`) |

## 3. API Contracts
- **`GET /api/v1/recommendations`** (authenticated, `401` otherwise):
  - Query: `category`, `subcategory`, `page`, `page_size` (1–50).
  - Returns `{ items: [{ announcement, relevance_score, reasons, matched_criteria }], pagination }`.
- **`GET /api/v1/recommendations/next-moves`** (authenticated, `401` otherwise):
  - Query: `limit` (1–10).
  - Returns `[{ announcement, action_label, reason, relevance_score }]`.
