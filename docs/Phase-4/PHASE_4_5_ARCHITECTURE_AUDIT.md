# MOTION — Phase 4.5.0: Institutional Access & Administration Architecture Audit

**Date:** 2026-12-14  
**Status:** Audit Only — No application code or database migrations modified; Phase 5 remains unstarted.  
**Purpose:** Architect MOTION's transition from student-mailbox-coupled Microsoft Entra login to an **administrator-controlled institutional platform** with:
1. Local student registration (`@abes.ac.in` + MOTION-specific password) gated by manual `pending_approval` -> `approved` activation.
2. Separation of **student authentication** from **administrative email ingestion** (preserving MSAL/Graph for authorized central/admin mailboxes + adding manual `.msg`/`.eml` batch import into the existing intelligence pipeline).
3. Role-based access control (`student`, `moderator`, `admin`), `/admin` console, and closure of anonymous access to live institutional feeds.

---

## 1. Current Architecture & Verified Implementation Findings

1. **Modular Monolith & Worker:** `backend/app/modules/` cleanly separates `authentication`, `users_institutions`, `mail_connections`, `ingestion_sync`, `email_normalization`, `sender_filtering`, `deduplication`, `classification_extraction`, `validation_privacy`, `announcements_moderation`, `bookmarks_personalization`, and `background_jobs`.
2. **Documentation vs. Code Drift:**
   - `docs/IMPLEMENTATION_PLAN.md` still lists Phase 4 as `Pending`, whereas Phases 1–4 (Milestones 1–4) are implemented and verified (`0003_profile_preferences` Alembic head, 40 backend tests, 8 frontend tests).
   - `backend/pyproject.toml` does not yet include a password-hashing library (e.g., `argon2-cffi`).
3. **Anonymous Feed Exposure (Critical Finding):**
   - `backend/app/modules/announcements_moderation/router.py` uses `get_optional_current_user` on all four endpoints (`GET /api/v1/announcements`, `/categories`, `/upcoming`, `/{announcement_id}`).
   - When `current_user is None`, `AnnouncementQueryService._load_visible_shared()` returns all `publication_status == "published"` and `visibility == "PUBLIC"` announcements. While safe for synthetic Phase 4 dev seeds, **in production this would expose real institutional announcements to unauthenticated internet callers**.
4. **SourceMessage Coupling to Graph Connections (Critical Finding):**
   - `backend/app/modules/ingestion_sync/models.py` defines `SourceMessage.mail_connection_id` as `nullable=False` (`ForeignKey("mail_connections.id", ondelete="CASCADE")`) with `UniqueConstraint("mail_connection_id", "external_message_id", name="uq_source_message_connection_external_id")`.
   - Manual `.msg`/`.eml` imports cannot currently be persisted without either making `mail_connection_id` nullable or creating fake `MailConnection` records (which must be avoided).

---

## 2. Authentication & Microsoft Integration Dependencies

| Component | Current Implementation | Coupling / Gap |
|---|---|---|
| **Login Flow** | `GET /api/v1/auth/microsoft/login` & `/callback` (`backend/app/modules/authentication/router.py`) -> `AuthService.complete_microsoft_login()` (`service.py`). | Directly couples user creation/login to MSAL code exchange (`MsalClientProtocol`) AND creates/updates a `MailConnection` (`Mail.Read`) + `SyncState` on every login. |
| **Session Issuance & Validation** | `sign_payload()` / `verify_signed_payload()` (`backend/app/core/security.py`): HMAC-SHA256 signed JSON containing `{"user_id", "institution_id", "exp"}` (`ttl_seconds = 604800`, 7 days), stored in HTTP-only `motion_session` cookie (`SameSite=Lax`, `Secure` via `settings.session_cookie_secure`). | Stateless cookie has **no server-side revocation / session version**, so suspending a user only blocks them if `get_current_user()` checks DB status (currently `user.is_active`), and compromised cookies cannot be invalidated individually without a `session_version` / `token_version` check. |
| **CSRF Protection** | `generate_csrf_token()` + `require_csrf()` (`dependencies.py`) comparing `motion_csrf` cookie against `X-CSRF-Token` header via `hmac.compare_digest`. | Reusable as-is for password login, registration, logout, and `/admin` mutations. |
| **Auth Dependencies** | `get_current_user()` and `get_optional_current_user()` (`dependencies.py`) load `User` by UUID and check `user is None or not user.is_active`. | Does not check `account_status` (`pending_approval`, `approved`, `rejected`, `suspended`) or `session_version`. |
| **Endpoints Dependent on Auth** | `GET /auth/me`, `POST /auth/logout`, `GET/PATCH /profile`, `GET/PUT /preferences`, `GET/POST/DELETE /bookmarks*`, `GET /recommendations*`, `mail_connections/router.py`, `ingestion_sync` triggers. | `announcements_moderation/router.py` uses `get_optional_current_user` (must switch to `get_current_user` + `approved` check for real feeds). |
| **Frontend Auth State** | `DashboardShell.tsx` (`frontend/src/components/layout/DashboardShell.tsx`) calls `fetchAuthMe()` (`frontend/src/api/user.ts`) alongside `fetchAnnouncements()` and `fetchUpcomingAnnouncements()`. | Currently `DashboardShell` renders announcements even when `isAuthenticated === false` (returning `401` on `/auth/me`). No `/login`, `/register`, `/pending-approval`, or `/admin` routes exist in `frontend/src/App.tsx`. |

---

## 3. Reusable Components

1. **Session & CSRF Infrastructure:** `sign_payload`, `verify_signed_payload`, `generate_csrf_token`, `verify_csrf`, `SESSION_COOKIE_NAME`, `CSRF_COOKIE_NAME` in `backend/app/core/security.py`.
2. **Token Encryption:** `encrypt_token_cache` / `decrypt_token_cache` (Fernet) for administrative Graph connections.
3. **MSAL & Graph Ingestion:** `MsalClientProtocol`, `HttpGraphClient` / mock Graph client, `SyncState`, `MailConnection`, and `ingestion_sync/service.py` — preserved intact for admin-managed institutional mailboxes.
4. **Intelligence Pipeline:** `email_normalization`, `sender_filtering`, `deduplication`, `classification_extraction` (`pipeline.py`, `MockLLMAdapter`, `HttpLLMAdapter`), `validation_privacy`, `AnnouncementCandidate`, `ExtractionRun`, and PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` job worker (`background_jobs/worker.py`).
5. **Audit & Moderation Tables:** `AuditLog` (`background_jobs/models.py`) and `ModerationEvent` (`announcements_moderation/models.py`).
6. **Frontend Design System & Dashboard:** Custom MOTION SVG wordmark, light/dark themes (`ThemeContext.tsx`), `DashboardShell`, `OverviewPage`, `DashboardPage`, `ProfilePage`, `InterestsPage`, `LandingPage`, `recommendations.ts`, `user.ts`.

---

## 4. Required Backend Changes (Planned for Phases 4.5.1–4.5.4)

1. **Password Hashing & Local Auth (`authentication`):**
   - Add `argon2-cffi` to `backend/pyproject.toml` (Argon2id with per-user salt).
   - Add `POST /api/v1/auth/register` (validates exact `@abes.ac.in` domain, normalizes email `strip().lower()`, enforces unique email, creates `User` with `account_status="pending_approval"`, `role="student"`, `is_active=True`, plus empty `UserProfile`).
   - Add `POST /api/v1/auth/login` (verifies Argon2id hash with constant-time failure response; checks `account_status` — `approved` gets full session; `pending_approval` gets restricted status session or explicit status response; `rejected`/`suspended` rejected with `403`; issues `motion_session` + `motion_csrf` cookies).
   - Add `POST /api/v1/auth/password-reset-request` / admin-assisted pilot password reset flow (or controlled reset token) so students never share Outlook passwords.
   - Add in-memory / PostgreSQL-backed rate limiting on `/auth/register` and `/auth/login` (IP + normalized email).
2. **Account Status & Role Guards (`authentication/dependencies.py`):**
   - Enforce `session_version` match between signed cookie and `User.session_version` (incremented on suspension, password reset, or logout-all).
   - Split dependencies:
     - `get_authenticated_user`: any valid non-suspended session (allows `pending_approval` only on `/auth/me`, `/auth/status`, `/auth/logout`).
     - `get_approved_student` (default `get_current_user` for student endpoints): requires `account_status == "approved"` and `is_active == True`.
     - `require_roles("moderator", "admin")`: server-side RBAC dependency for `/admin` endpoints.
3. **Close Anonymous Live Feed Access (`announcements_moderation/router.py`):**
   - Require `get_approved_student` on `/api/v1/announcements*`.
   - Separate public product preview into static/synthetic frontend preview data (or an explicitly synthetic non-DB `/api/v1/preview/announcements` if needed), never serving real DB announcements anonymously.
4. **Admin & Moderation Services (`admin` / `announcements_moderation`):**
   - Approval queue endpoints (list/search/sort/filter `User` by `account_status`, approve/reject with optional reason, write `AuditLog`).
   - Student management (suspend/reactivate, increment `session_version` on suspension, write `AuditLog`).
   - Candidate moderation (list `AnnouncementCandidate`, edit fields, assign `PUBLIC`/`COHORT`/`PERSONAL`, publish to `Announcement`, reject/archive/unpublish, write `ModerationEvent` + `AuditLog`).
5. **Manual `.msg` / `.eml` Import (`ingestion_sync`):**
   - Accept multipart `.msg`/`.eml` uploads (size-bounded, MIME/OLE2 validated, sanitized), create `ImportBatch` + `SourceMessage` (`mail_connection_id=None`, `ingestion_source_type="manual_import"`), and enqueue existing extraction jobs in `jobs`.

---

## 5. Required Frontend Changes (Planned for Phases 4.5.1–4.5.3)

1. **Public vs. Authenticated Boundary (`App.tsx`, `DashboardShell.tsx`):**
   - Add `/login`, `/register`, and `/pending-approval` routes styled in MOTION's existing black/white/neutral design tokens.
   - Keep `/` (`LandingPage`) public with its existing synthetic product preview isolated from live APIs.
   - Redirect unauthenticated visitors on `/dashboard`, `/announcements`, `/saved`, `/discover/*`, `/interests`, `/profile`, `/settings` to `/login`; redirect `pending_approval` users to `/pending-approval`.
2. **Admin Console (`/admin/*`):**
   - Protected by server-enforced `role in ("moderator", "admin")` (plus frontend route guard based on `GET /auth/me` `role`).
   - Sections: Admin Overview (DB-backed counts), Student Approval Queue, Student Management, Announcement Moderation, and Email Import & Source Management.

---

## 6. Proposed Database Schema & Migration Changes

**Existing `0003_profile_preferences` head remains untouched until Phase 4.5.1.**

### Proposed Migration `0004_auth_status_roles`
- **`users` table additions:**
  - `password_hash`: `String(255)`, nullable (`NULL` for legacy/MSAL-only rows until password set).
  - `account_status`: `String(32)`, `NOT NULL`, server default `'pending_approval'`, indexed (`pending_approval`, `approved`, `rejected`, `suspended`).
  - `approved_at`: `DateTime(timezone=True)`, nullable.
  - `approved_by_user_id`: `Uuid`, nullable, FK -> `users.id` (`ON DELETE SET NULL`).
  - `decision_reason`: `Text`, nullable.
  - `session_version`: `Integer`, `NOT NULL`, server default `1` (incremented on suspension/password reset to invalidate active cookies immediately).
  - `last_login_at`: `DateTime(timezone=True)`, nullable.
- **Constraints & Indexes:** `ix_users_account_status` on `users(institution_id, account_status, created_at)`.
- **Backward Compatibility & Existing User Strategy:**
  - Existing rows in `users` must **NOT** be auto-promoted to `admin` or auto-approved blindly in production migrations. Migration `0004` sets `server_default='pending_approval'`; any existing synthetic dev seed user can be explicitly updated by the dev seed script, while real accounts require explicit admin approval.
  - Reversible `downgrade()` drops the added columns and index cleanly.

### Proposed Migration `0005_manual_import_batches`
- **New `import_batches` table:** `id` (UUID PK), `institution_id` (FK), `uploaded_by_user_id` (FK -> `users.id`), `status` (`queued`/`processing`/`completed`/`failed`), `total_files`, `processed_count`, `duplicate_count`, `filtered_count`, `failed_count`, `created_at`, `completed_at`.
- **`source_messages` table modifications:**
  - Alter `mail_connection_id` from `NOT NULL` to `nullable=True`.
  - Add `ingestion_source_type` (`String(32)`, `NOT NULL`, server default `'microsoft_graph'`).
  - Add `import_batch_id` (`Uuid`, nullable, FK -> `import_batches.id`, `ON DELETE SET NULL`, indexed).
  - Add `source_file_sha256` (`String(64)`, nullable) and `original_filename` (`String(255)`, nullable).
  - Replace `uq_source_message_connection_external_id` with two PostgreSQL partial unique indexes:
    1. `(mail_connection_id, external_message_id) WHERE mail_connection_id IS NOT NULL`
    2. `(institution_id, source_file_sha256) WHERE source_file_sha256 IS NOT NULL`
  - **Downgrade:** Fails safely or requires deleting `mail_connection_id IS NULL` rows before restoring `NOT NULL`.

---

## 7. Proposed API Endpoints & Authorization Requirements

| Endpoint | Method | Auth / Role Required | Purpose |
|---|---|---|---|
| `/api/v1/auth/register` | `POST` | Public (rate-limited) | Register `@abes.ac.in` student as `pending_approval` |
| `/api/v1/auth/login` | `POST` | Public (rate-limited) | Verify Argon2id password; issue session + CSRF cookies |
| `/api/v1/auth/logout` | `POST` | Authenticated + CSRF | Clear session & CSRF cookies |
| `/api/v1/auth/me` | `GET` | Authenticated (incl. `pending_approval`) | Return user, `role`, `account_status`, `csrf_token` |
| `/api/v1/announcements*` | `GET` | `approved` user | Institutional feed (no anonymous access) |
| `/api/v1/admin/overview` | `GET` | `moderator` or `admin` | DB-backed student, moderation, and import counts |
| `/api/v1/admin/students` | `GET` | `admin` | Search/filter/sort students by `account_status` |
| `/api/v1/admin/students/{id}/approve` | `POST` | `admin` + CSRF | Transition `pending_approval`/`rejected` -> `approved` |
| `/api/v1/admin/students/{id}/reject` | `POST` | `admin` + CSRF | Transition `pending_approval` -> `rejected` (with reason) |
| `/api/v1/admin/students/{id}/suspend` | `POST` | `admin` + CSRF | Transition `approved` -> `suspended` + bump `session_version` |
| `/api/v1/admin/students/{id}/reactivate` | `POST` | `admin` + CSRF | Transition `suspended` -> `approved` |
| `/api/v1/admin/candidates` | `GET` | `moderator` or `admin` | List extracted `AnnouncementCandidate` queue |
| `/api/v1/admin/candidates/{id}/publish` | `POST` | `moderator` or `admin` + CSRF | Edit/assign visibility & publish `Announcement` |
| `/api/v1/admin/candidates/{id}/reject` | `POST` | `moderator` or `admin` + CSRF | Reject candidate + record `ModerationEvent` |
| `/api/v1/admin/announcements/{id}/unpublish` | `POST` | `moderator` or `admin` + CSRF | Unpublish/archive `Announcement` |
| `/api/v1/admin/imports` | `POST`/`GET` | `admin` (+ CSRF on POST) | Upload `.msg`/`.eml` batch, view progress/history, retry failed jobs |

---

## 8. Administrator Provisioning & RBAC Strategy

- **Minimal Pilot Roles:** Three roles are sufficient for the controlled ABES pilot:
  1. `student` (default on registration; cannot access `/admin` or other students' data).
  2. `moderator` (can review/edit/publish/reject `AnnouncementCandidate` and unpublish `Announcement`, cannot approve/suspend student accounts or manage system sources).
  3. `admin` (full student approval/suspension, moderation, and ingestion/import management; `super_admin` is unnecessary for a single-institution pilot).
- **Secure Admin Provisioning:**
  - Provisioned exclusively via an explicit server-side CLI command (e.g., `python -m app.cli create-admin --email ... --institution abes`) using an interactive password prompt or one-time environment variable, creating `role="admin"`, `account_status="approved"`, and recording an `AuditLog` entry.
  - **Never** auto-promote the first registered user, **never** accept `role` or `account_status` in `POST /auth/register`, and **never** hardcode admin passwords in source code or migrations.

---

## 9. Account Approval State-Transition Design

- **States:** `pending_approval`, `approved`, `rejected`, `suspended`.
- **Allowed Transitions (Admin-only, recorded in `AuditLog`):**
  - `pending_approval` -> `approved` | `rejected`
  - `rejected` -> `approved` (re-review)
  - `approved` -> `suspended` (immediately increments `User.session_version`, invalidating active cookies)
  - `suspended` -> `approved`
- **Access Matrix:**
  - `pending_approval`: Can call `/auth/me` and `/auth/logout` to view pending screen; **403** on feeds, recommendations, profile edits, bookmarks, and `/admin`.
  - `approved`: Full access to student endpoints matching their `role`.
  - `rejected` / `suspended`: Login blocked (`403`); any existing session cookie rejected (`401`/`403`) on `get_current_user()`.

---

## 10. Manual Import Integration Strategy

1. Admin uploads `.msg` / `.eml` files via `POST /api/v1/admin/imports`.
2. Backend validates file extension, magic bytes/MIME structure, and max file/batch size (e.g., <= 10 MB/file, <= 50 files/batch), computes `source_file_sha256`, and creates an `ImportBatch` row.
3. Duplicate SHA-256 files within the same institution are skipped (`duplicate_count += 1`) without creating duplicate `SourceMessage` rows.
4. Valid files are parsed (reusing existing `.msg`/`.eml` extraction helpers from the Phase 3.5 evaluation tooling), stored in `SourceMessage` (`mail_connection_id=None`, `ingestion_source_type="manual_import"`, `import_batch_id=...`), and enqueued into `jobs` for the existing worker pipeline (`email_normalization` -> `sender_filtering` -> `deduplication` -> `classification_extraction` -> `validation_privacy` -> `AnnouncementCandidate`).
5. Raw email bodies stay strictly in `source_messages` and are never exposed to student APIs; candidates require human moderation before becoming `PUBLISHED` `Announcement` rows.

---

## 11. Security Risks & Mitigations

| Risk | Mitigation |
|---|---|
| **Student impersonation via unverified `@abes.ac.in` registration** | Exact domain check (`email.endswith("@abes.ac.in")`), normalized lowercase uniqueness, and mandatory manual admin verification (`pending_approval` -> `approved`) before feed access. |
| **Credential brute-force / password cracking** | Argon2id hashing (`argon2-cffi`), minimum password length/complexity validation, rate limiting by IP + email, generic login failure messages. |
| **Privilege escalation / self-approval** | Server-side Pydantic schemas omit `role` and `account_status`; `require_roles()` enforces RBAC on every `/admin` route; `AuditLog` records every admin decision. |
| **Stale session after suspension** | `User.session_version` embedded in signed cookie and verified against DB on every request; bumped on suspension/password reset. |
| **Anonymous institutional feed leakage** | Replace `get_optional_current_user` with `get_approved_student` on `/api/v1/announcements*`; keep `/` landing preview strictly synthetic. |
| **Malicious / oversized `.msg` or `.eml` uploads** | Strict size/count caps, attachment binary stripping (text/HTML body only), HTML sanitization (`bleach`/existing normalizer), no `dangerouslySetInnerHTML` in React. |
| **Graph token exposure** | Keep MSAL token caches Fernet-encrypted in `mail_connections` strictly for admin-connected institutional mailboxes; never expose in `/auth/me` or `/admin` JSON. |
| **Distinction of Trust Boundaries** | Keep **Authentication** (MOTION session), **Application Authorization** (`account_status` + `role`), **Mailbox Authorization** (admin Graph `Mail.Read`), and **Publication Approval** (`ModerationEvent` -> `published`) strictly separate. |

---

## 12. Backward-Compatibility Considerations

- Existing 14+ tables, `0001`–`0003` migrations, synthetic dev seeds, recommendation engine, and Phase 4 student UI remain intact.
- Existing MSAL/Graph endpoints (`/auth/microsoft/*`, `mail_connections/*`) are preserved and scoped to administrative mailbox connection use cases rather than deleted.
- Existing `TestClient` tests using `sign_payload({"user_id": ..., "institution_id": ...})` can remain compatible if `verify_signed_payload` treats missing `session_version` as `1` (or tests are updated alongside Phase 4.5.1/4.5.2).

---

## 13. Ordered Implementation Milestones & Acceptance Criteria

1. **Phase 4.5.0 — Architecture Audit (Current):** `docs/PHASE_4_5_ARCHITECTURE_AUDIT.md` approved by user.
2. **Phase 4.5.1 — Independent MOTION Authentication:** Add `argon2-cffi`, migration `0004`, `/auth/register`, `/auth/login`, rate limiting, `session_version`, `/login` + `/register` + `/pending-approval` frontend pages. *Acceptance:* Student can register (`@abes.ac.in`), get `pending_approval`, and log in with Argon2id password.
3. **Phase 4.5.2 — Account Approval, Roles & Access Control:** Enforce `account_status == "approved"` on student routes, close anonymous `/api/v1/announcements*` access, add `require_roles()` + CLI `create-admin` command. *Acceptance:* Pending/suspended/anonymous requests fail closed (`401`/`403`); approved student accesses feeds.
4. **Phase 4.5.3 — Admin Dashboard & Moderation:** Build `/admin` backend endpoints + frontend console (Overview, Approval Queue, Student Management, Candidate Moderation, `AuditLog`/`ModerationEvent`). *Acceptance:* Admin approves student and publishes moderated candidate; student sees it in feed.
5. **Phase 4.5.4 — Multi-Source Email Ingestion & Manual Import:** Migration `0005` (`ImportBatch`, nullable `mail_connection_id`), `.msg`/`.eml` batch upload -> existing `jobs` worker pipeline, admin import UI + Graph connection management. *Acceptance:* Batch `.msg`/`.eml` upload produces moderated candidates without fake `MailConnection` rows.
6. **Phase 4.5.5 — End-to-End Verification & Pilot Readiness:** Full security/privacy regression suite, Postgres migration upgrade/downgrade test, Playwright/browser verification, pilot runbook.
7. **Phase 5 — Controlled ABES College Pilot:** Begins only after Phase 4.5.5 sign-off.

---

## 14. Decisions Requiring User Approval

1. **Public Preview Policy:** Confirm that `/` landing page will use static synthetic preview data only, and `/api/v1/announcements*` will strictly require an `approved` authenticated student (returning `401` to anonymous callers).
2. **Pilot Password Recovery:** Confirm whether pilot password resets should be **admin-initiated one-time reset links/codes** (since student mailbox/SMTP OTP is not yet wired) or whether outbound SMTP is available.
3. **Legacy MSAL Student Login Route:** Confirm whether `/auth/microsoft/login` should be restricted to `admin` mailbox connection (`/admin/mail-connections/microsoft/login`) during the pilot so students are not shown an Outlook login button.
4. **Role Set:** Confirm the 3-role model (`student`, `moderator`, `admin`) is sufficient for the ABES pilot without needing a separate `super_admin` role.
