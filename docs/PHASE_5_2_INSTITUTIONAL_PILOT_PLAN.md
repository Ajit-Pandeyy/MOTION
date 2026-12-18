# MOTION — Phase 5.2 Institutional Pilot Plan (ABES Engineering College)

**Status:** Proposed Pilot Specification (Pending Institutional Approval & Pilot Launch)  
**Target Cohort:** ~20–30 consenting ABES Engineering College B.Tech students  
**Ingestion Mode:** Authorized Administrative Manual `.msg`/`.eml` Imports (with optional Microsoft Graph once Entra ID is approved)  
**Intelligence Mode:** Deterministic Pipeline (`LLM_PROVIDER=none`, \$0 external AI cost)

---

## 1. Pilot Purpose & Scope

The controlled institutional pilot validates MOTION's end-to-end usefulness, classification/extraction reliability, moderation workload, and privacy boundaries with a small cohort of consenting ABES Engineering College students before broader rollout.

### Included Capabilities
1. **Institutional Student Registration:** Students register with their `@abes.ac.in` email, full name, institution (`ABES Engineering College`), and a MOTION-specific Argon2id-hashed password. Students do **not** connect their personal Outlook mailboxes or grant Microsoft Graph permissions.
2. **Manual Identity Verification & Approval:** Accounts start in `pending_approval` and are manually reviewed and approved by the MOTION administrator via `/admin/approvals` (since `@abes.ac.in` domain syntax alone is not proof of identity in the pilot without SSO/OTP).
3. **Academic Profile & Interest Configuration:** Approved students configure branch, academic year, semester, graduation year, skills, career goals, and preferred categories (`/profile`, `/interests`).
4. **Personalized Overview & Recommendations:** Backend-driven deterministic relevance ranking (`0–100` score in `RecommendationService`) powering `Picked for You` and `Your Next Moves`.
5. **Campus-Wide Category Discovery & Feed Modes:** `For Me`, `All Campus`, and `Upcoming Only` tabs across all eight taxonomy categories (`student_achievements`, `hackathons_competitions`, `internships_placements`, `career_opportunities`, `workshops_events`, `academic`, `notices_administration`, `miscellaneous`).
6. **Upcoming Deadlines & Bookmarks:** Chronological deadline tracking and persistent owner-scoped bookmarks (`/saved`).
7. **Visual Posters & Announcement Details:** Original embedded/attached email posters extracted by `MediaService`, moderated explicitly by admins, and served through protected `/api/v1/media/{id}` endpoints.
8. **Administrative Ingestion & Moderation:** Authorized `.msg`/`.eml` batch imports (`/admin/sources`) processed by the PostgreSQL background worker, followed by mandatory human moderation and publication (`/admin/moderation`).

### Explicitly Out of Scope for Initial Pilot
- Real-time student Outlook mailbox connections or automated student email scraping.
- Unmoderated / automatic AI publication (`LLM_PROVIDER=none` remains enforced).
- External LLM API calls without separate IT data-processing approval and budget authorization.
- Public unauthenticated institutional feed access or multi-college federation.

---

## 2. Pilot Rollout Phases

| Stage | Activity | Gate / Exit Criteria |
|---|---|---|
| **Stage 0: Pre-Pilot Sign-Off** | College IT & faculty mentor review `INSTITUTIONAL_IT_APPROVAL_REQUIREMENTS.md` and `DATA_PRIVACY_AND_GOVERNANCE.md`. | Written authorization for pilot cohort & curated official email sources. |
| **Stage 1: Infrastructure & Admin Provisioning** | Provision HTTPS host, PostgreSQL 16 + automated backups, persistent `media_storage` volume, `APP_ENV=production` validation, and admin CLI account (`create-admin`). | `/api/v1/health/ready` returns `ready`, worker running under process supervisor. |
| **Stage 2: Seeded Content & Smoke Check** | Admin imports 1–2 weeks of authorized institutional `.msg`/`.eml` announcements, reviews candidates/posters, and publishes initial `PUBLIC`/`COHORT` items. | Zero `PERSONAL` leaks; all posters verified; smoke tests pass. |
| **Stage 3: Controlled Cohort Onboarding (2–4 Weeks)** | 20–30 consenting students register (`@abes.ac.in`), admin verifies and approves accounts, students configure interests and use MOTION daily. | Weekly metric review of accuracy, latency, moderation time, and student feedback. |
| **Stage 4: Pilot Evaluation** | Collect quantitative metrics and student survey results; compile findings for Phase 5.3 / Phase 6 decision. | All success criteria evaluated honestly against observed data. |

---

## 3. Measurable Pilot Success Criteria

| Dimension | Metric | Target Threshold | Measurement Method |
|---|---|---|---|
| **Classification Accuracy** | % of imported institutional announcements assigned the correct primary category after deterministic extraction | ≥ 90% | Moderator edit logs (`moderation_events` / candidate overrides) |
| **Date & Link Extraction Accuracy** | % of published announcements with accurate deadlines/event dates and valid registration URLs (no fabricated dates or event-end-as-deadline confusion) | ≥ 95% | Moderator verification during review |
| **Duplicate Prevention** | Duplicate canonical announcements reaching the student feed from forwarded/repeated emails | 0% (0 duplicates published) | Deduplication audit & moderator queue inspection |
| **Recommendation Relevance** | Student-reported relevance of `Picked for You` and `Your Next Moves` | ≥ 75% positive rating | End-of-pilot student feedback form |
| **Announcement Discovery Experience** | Students finding at least 1 relevant opportunity/deadline they would have missed in email | ≥ 70% of respondents | End-of-pilot student survey |
| **Student Satisfaction** | Overall pilot satisfaction / willingness to continue using MOTION | ≥ 4.0 / 5.0 | End-of-pilot student survey |
| **Admin Moderation Workload** | Average moderator time to review, verify poster, and publish an imported batch | ≤ 10 minutes / batch | Operational timing log during pilot |
| **Privacy & Access-Control Incidents** | Unauthorized access to `PERSONAL` items, unapproved accounts, cross-student data leaks, or unapproved media | **0 incidents** (Release blocker) | Audit logs, RBAC tests, and incident log |

---

## 4. Operational Risks & Mitigations

- **Manual Identity Verification Overhead:** Mitigated by keeping pilot cohort small (20–30 known consenting students) and using `/admin/approvals` queue; long-term solution is Microsoft Entra SSO for students if IT approves.
- **Worker Process Restarts:** Mitigated by running `python -m app.modules.background_jobs.worker` under a process supervisor (`systemd` or Docker Compose `restart: unless-stopped`) so `queued` jobs resume reliably.
- **In-Memory Rate Limiter:** Current sliding-window rate limiter (`auth_login_rate_limit_per_minute`, `auth_register_rate_limit_per_minute`) is per-process; pilot must run a single API worker process until Redis-backed rate limiting is added for multi-worker scaling.
