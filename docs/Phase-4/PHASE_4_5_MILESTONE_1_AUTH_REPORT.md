# MOTION — Phase 4.5.1: Independent Authentication & Secure Account Foundation Report

**Date:** 2026-12-14  
**Status:** Completed; Phase 4.5.2 and Phase 5 have **not** been started.

---

## 1. Files Created and Modified
**Backend**
- Modified [pyproject.toml](file:///Users/ajterminator45/Desktop/MOTION/backend/pyproject.toml) — added `argon2-cffi>=23.1.0,<26.0.0`.
- Created [20261214_0004_auth_status_roles.py](file:///Users/ajterminator45/Desktop/MOTION/backend/alembic/versions/20261214_0004_auth_status_roles.py) — migration `0004_auth_status_roles`.
- Modified [config.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/core/config.py) — added `allowed_institution_slug`, `allowed_institution_name`, `allowed_email_domain` (`abes.ac.in`), and auth rate-limit settings.
- Modified [security.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/core/security.py) — added Argon2id `hash_password()` and constant-time `verify_password()`.
- Created [rate_limit.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/core/rate_limit.py) — thread-safe `SlidingWindowRateLimiter`.
- Modified [models.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/users_institutions/models.py) — added `password_hash`, `account_status`, `session_version`, `approved_at`, `approved_by_user_id`, `decision_reason`, `last_login_at`, check constraints on `users`, and `cohort_verified` on `user_profiles`.
- Modified [dependencies.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/authentication/dependencies.py) — added `get_authenticated_user`, `get_current_user` (approved-only), `require_roles()`, and `session_version` enforcement.
- Modified [service.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/authentication/service.py) — implemented `parse_and_validate_institutional_email`, `register_student`, `authenticate_student`, and admin-only `bind_admin_mailbox`.
- Modified [router.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/authentication/router.py) — implemented `/auth/csrf`, `/auth/register`, `/auth/login`, `/auth/me`, `/auth/logout`, and restricted `/auth/microsoft/*` to `admin`.
- Modified [router.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/announcements_moderation/router.py) & [service.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/announcements_moderation/service.py) — closed anonymous feed access (`get_current_user`) and enforced `cohort_verified` in `_is_cohort_eligible`.
- Modified [recommendations.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/bookmarks_personalization/recommendations.py) — enforced `cohort_verified` in `_passes_hard_eligibility`.
- Created [test_phase4_5_1_auth.py](file:///Users/ajterminator45/Desktop/MOTION/backend/tests/test_phase4_5_1_auth.py) and updated Phase 2 & Phase 4 test fixtures for `session_version`, `account_status="approved"`, `cohort_verified=True`, and admin-bound MSAL.

**Frontend**
- Modified [user.ts](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/api/user.ts) — added `account_status`, `ensureCsrfToken`, `registerStudent`, `loginStudent`, `logoutStudent`.
- Created [AuthContext.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/context/AuthContext.tsx) — `AuthProvider`, `useAuth`, and `ProtectedStudentRoute`.
- Created [RegisterPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/RegisterPage.tsx), [LoginPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/LoginPage.tsx), [PendingApprovalPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/PendingApprovalPage.tsx).
- Modified [LandingPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/LandingPage.tsx), [TopBar.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/components/layout/TopBar.tsx), [App.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/App.tsx), and [App.test.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/App.test.tsx).

---

## 2. Database Backup & Migration Results
- **Pre-migration backup:** `/Users/ajterminator45/.gemini/antigravity/brain/46a8ebd7-a3ee-449c-808f-329d56551f40/scratch/motion_pre_4_5_1.sql` (`55K`, `users=0`, `mail_connections=0`).
- **Migration `0004_auth_status_roles`:** Verified `alembic upgrade head`, `alembic downgrade -1`, and re-upgrade to `0004_auth_status_roles (head)` against local PostgreSQL.

---

## 3. Authentication API Contracts
- `GET /api/v1/auth/csrf` -> sets `motion_csrf` cookie, returns `{ csrf_token }`.
- `POST /api/v1/auth/register` (CSRF + rate-limited) -> validates exact `@abes.ac.in` domain, `institution_slug="abes"`, password length `10..256`, `extra="forbid"`, hashes with Argon2id, creates `pending_approval` student + `UserProfile` + `AuditLog`, returns `201`.
- `POST /api/v1/auth/login` (CSRF + rate-limited) -> constant-time Argon2id verify, generic `401` on bad credentials, `403` on `rejected`/`suspended`, rotates `motion_session` + `motion_csrf`, returns `CurrentUserResponse` with `account_status`.
- `GET /api/v1/auth/me` -> returns `CurrentUserResponse` for `pending_approval` and `approved` users; `401` for missing/revoked/legacy cookies; `403` for `rejected`/`suspended`.
- `POST /api/v1/auth/logout` (CSRF) -> increments `session_version` in DB and clears cookies.

---

## 4. Account-State Authorization Matrix
| State | `/auth/me` & `/auth/logout` | `/announcements*`, `/recommendations*`, `/profile`, `/preferences`, `/bookmarks*` | `/auth/microsoft/*` |
|---|---|---|---|
| Anonymous | `401` | `401` | `401` |
| `pending_approval` | `200` | `403` (`account_pending_approval`) | `403` |
| `approved` (`student`) | `200` | `200` (institution & `cohort_verified` gated) | `403` |
| `approved` (`admin`) | `200` | `200` | `200` (admin mailbox binding) |
| `rejected` / `suspended` | `403` | `403` | `403` |

---

## 5. Session & CSRF Implementation
- `motion_session` embeds `session_version`, checked against `users.session_version` on every request; legacy cookies without `session_version` are rejected (`401`).
- `POST /auth/logout` increments `users.session_version`, preventing replay of copied cookies.
- `GET /api/v1/auth/csrf` initializes `motion_csrf` before login/registration; `require_csrf` enforces double-submit cookie/header verification on `/auth/register`, `/auth/login`, and `/auth/logout`.

---

## 6. Institutional Feed & Academic Eligibility Protections
- `/api/v1/announcements`, `/categories`, `/upcoming`, and `/{id}` now require `get_current_user` (`approved` account), returning `401` to anonymous callers and `403` to `pending_approval` users.
- `_is_cohort_eligible()` and `_passes_hard_eligibility()` require `user_profiles.cohort_verified == True` before granting access to `COHORT` announcements, preventing student `PATCH /api/v1/profile` edits from escalating cohort access.

---

## 7. Microsoft OAuth Boundary
- Public student login via Microsoft has been removed.
- `/api/v1/auth/microsoft/login` and `/callback` require `require_roles("admin")` and bind `MailConnection` to the authenticated administrator via `AuthService.bind_admin_mailbox()` without creating students or issuing student sessions.

---

## 8. Browser Verification & Screenshots (Light & Dark Themes)
Verified live against FastAPI (`127.0.0.1:8000`) + Vite (`127.0.0.1:5174`):
- `/dashboard` unauthenticated -> redirected to `/login`
- `/login` (light): `/Users/ajterminator45/.gemini/antigravity/brain/3d7c6871-603a-4f6a-b856-503772a51f09/browser_sandbox/screenshots/step_4_shot_1.png`
- `/login` (dark): `/Users/ajterminator45/.gemini/antigravity/brain/3d7c6871-603a-4f6a-b856-503772a51f09/browser_sandbox/screenshots/step_6_shot_1.png`
- `/register` (light): `/Users/ajterminator45/.gemini/antigravity/brain/3d7c6871-603a-4f6a-b856-503772a51f09/browser_sandbox/screenshots/step_20_shot_1.png`
- `/register` (dark): `/Users/ajterminator45/.gemini/antigravity/brain/3d7c6871-603a-4f6a-b856-503772a51f09/browser_sandbox/screenshots/step_20_shot_2.png`
- `/pending-approval` (light): `/Users/ajterminator45/.gemini/antigravity/brain/3d7c6871-603a-4f6a-b856-503772a51f09/browser_sandbox/screenshots/step_32_shot_1.png`
- `/pending-approval` (dark): `/Users/ajterminator45/.gemini/antigravity/brain/3d7c6871-603a-4f6a-b856-503772a51f09/browser_sandbox/screenshots/step_32_shot_2.png`

---

## 9. Test, Lint & Build Results
- **Backend Ruff (`cd backend && .venv/bin/ruff check app tests`)**: `All checks passed!` (0 errors).
- **Backend Pytest (`cd backend && .venv/bin/pytest -v`)**: **43 passed, 0 failed, 0 skipped**.
- **Frontend Vitest (`cd frontend && npm test`)**: **12 passed, 0 failed, 0 skipped**.
- **Frontend TypeScript (`cd frontend && npx tsc -b`)**: Passed (exit code `0`).
- **Frontend Production Build (`cd frontend && npm run build`)**: Passed (`dist/` built in `1.39s`).

---

## 10. Remaining Limitations & Next Tasks (Milestone 4.5.2)
- **Rate Limiter Scope:** `SlidingWindowRateLimiter` is in-memory per worker process; production multi-worker deployments behind a reverse proxy must configure trusted `X-Forwarded-For` handling or a shared store.
- **Milestone 4.5.2 Scope:** Implement CLI admin provisioning (`create-admin`), admin student approval/rejection/suspension APIs, `cohort_verified` assignment, and admin-assisted single-use password reset codes.
