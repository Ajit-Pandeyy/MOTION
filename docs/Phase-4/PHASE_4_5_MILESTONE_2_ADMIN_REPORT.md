# MOTION — Phase 4.5.2: Admin Provisioning, RBAC & Student Account Approval Report

**Date:** 2026-12-14  
**Status:** Completed; Phase 4.5.3 and Phase 5 have **not** been started.

---

## 1. Files Created and Modified
**Backend**
- Created [20261214_0005_password_reset_tokens.py](file:///Users/ajterminator45/Desktop/MOTION/backend/alembic/versions/20261214_0005_password_reset_tokens.py) — migration `0005_password_reset_tokens`.
- Modified [models.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/users_institutions/models.py) — added `PasswordResetToken`.
- Created [cli.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/cli.py) — `python -m app.cli create-admin` and `provision_admin()`.
- Created [admin/__init__.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/admin/__init__.py), [schemas.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/admin/schemas.py), [service.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/admin/service.py), [router.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/admin/router.py).
- Modified [main.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/main.py) — mounted `admin_router` under `/api/v1/admin`.
- Modified [users_institutions/service.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/users_institutions/service.py) — invalidates `cohort_verified` and writes `AuditLog` if a verified student edits academic fields (`degree_program`, `branch`, `academic_year`, `semester`, `graduation_year`).
- Modified [authentication/service.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/authentication/service.py) & [authentication/router.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/authentication/router.py) — added `complete_password_reset()` and `POST /api/v1/auth/password-reset/confirm`.
- Created [test_phase4_5_2_admin.py](file:///Users/ajterminator45/Desktop/MOTION/backend/tests/test_phase4_5_2_admin.py).

**Frontend**
- Modified [user.ts](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/api/user.ts) — added `confirmPasswordReset()`.
- Created [ResetPasswordPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/ResetPasswordPage.tsx).
- Modified [App.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/App.tsx) & [LoginPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/LoginPage.tsx).

---

## 2. Database Backup & Migration Status
- **Pre-migration backup:** `/Users/ajterminator45/.gemini/antigravity/brain/46a8ebd7-a3ee-449c-808f-329d56551f40/scratch/motion_pre_4_5_2.sql` (`58K`).
- **Migration `0005_password_reset_tokens`:** Verified `alembic upgrade head`, `alembic downgrade -1`, and re-upgrade to `0005_password_reset_tokens (head)`. (Manual import migration `0006` was not created.)

---

## 3. Exact Administrator Provisioning Command
Run from `backend/`:
```bash
.venv/bin/python -m app.cli create-admin
```
The CLI prompts interactively for institutional email (`@abes.ac.in`), full name, institution slug (`abes`), and hidden password (`getpass.getpass`), hashes with Argon2id, creates an `approved` `admin` account, records `admin_provisioned` in `audit_logs`, and refuses to overwrite or silently promote any existing account.

---

## 4. Role & Authorization Matrix
| Capability | `student` | `moderator` | `admin` |
|---|---|---|---|
| Approved Student Feed, Profile, Preferences, Bookmarks, Recommendations | Yes (own/eligible) | Yes (own/eligible) | Yes (own/eligible) |
| Student Approval, Rejection, Suspension, Reactivation (`/api/v1/admin/students*`) | `403` | `403` | Yes (same institution) |
| Cohort Verification (`/api/v1/admin/students/{id}/verify-cohort`) | `403` | `403` | Yes |
| Admin-Assisted Password Recovery (`/api/v1/admin/students/{id}/password-reset`) | `403` | `403` | Yes |
| Audit Log History (`/api/v1/admin/audit-logs`) | `403` | `403` | Yes (same institution) |
| Microsoft Mailbox OAuth Binding (`/api/v1/auth/microsoft/*`) | `403` | `403` | Yes |

---

## 5. Student Management API Contracts
- `GET /api/v1/admin/students` — paginated (`page`, `page_size`), searchable (`q` on name/email), filterable (`account_status`), sortable (`newest`/`oldest`).
- `GET /api/v1/admin/students/{id}` — student summary + academic profile + `cohort_verified` + decision metadata.
- `POST /api/v1/admin/students/{id}/approve` (CSRF) — `pending_approval | rejected -> approved` (concurrency-safe conditional update).
- `POST /api/v1/admin/students/{id}/reject` (CSRF) — `pending_approval -> rejected`.
- `POST /api/v1/admin/students/{id}/suspend` (CSRF) — `approved | pending_approval -> suspended` + increments `session_version`.
- `POST /api/v1/admin/students/{id}/reactivate` (CSRF) — `suspended -> approved`.
- `POST /api/v1/admin/students/{id}/verify-cohort` (CSRF) — sets verified academic attributes and `cohort_verified`.
- `POST /api/v1/admin/students/{id}/password-reset` (CSRF) — issues 30-min single-use token.
- `GET /api/v1/admin/audit-logs` — paginated institution audit history.

---

## 6. Cohort Verification Behavior
- Unverified students (`cohort_verified=False`) fail closed on `COHORT` announcements in both `AnnouncementQueryService` and `RecommendationService`.
- If a verified student edits `degree_program`, `branch`, `academic_year`, `semester`, or `graduation_year` via `PATCH /api/v1/profile`, `cohort_verified` is automatically reset to `False` and `cohort_verification_invalidated` is logged in `audit_logs`.
- Editing `skills`, `career_goals`, or `preferences` does **not** invalidate `cohort_verified`.

---

## 7. Password Recovery Procedure
1. After verifying the student's identity out-of-band, the admin calls `POST /api/v1/admin/students/{id}/password-reset`, receiving a 30-minute single-use `reset_token` (stored only as a SHA-256 hash in `password_reset_tokens`).
2. The admin delivers the token out-of-band; the student submits it with their new password on `/reset-password` (`POST /api/v1/auth/password-reset/confirm`).
3. Consumption is atomic (`UPDATE ... WHERE used_at IS NULL AND expires_at >= now`), increments `session_version` (revoking old sessions), and preserves `role` and `account_status` (rejected/suspended accounts cannot reset).

---

## 8. Audit Logging Coverage
Recorded in `audit_logs` (with `institution_id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `metadata_json`, `created_at` — never storing passwords, tokens, or token hashes):
`admin_provisioned`, `student_registered`, `student_approved`, `student_rejected`, `student_suspended`, `student_reactivated`, `cohort_verified`, `cohort_verification_revoked`, `cohort_verification_invalidated`, `password_recovery_initiated`, `password_recovery_completed`.

---

## 9. Test & Build Results
- **Backend Ruff (`cd backend && .venv/bin/ruff check app tests`)**: `All checks passed!`
- **Backend Pytest (`cd backend && .venv/bin/pytest -v`)**: **47 passed, 0 failed, 0 skipped**
- **Frontend Vitest (`cd frontend && npm test`)**: **12 passed, 0 failed, 0 skipped**
- **Frontend TypeScript (`cd frontend && npx tsc -b`) & Vite Build (`cd frontend && npm run build`)**: Passed (`dist/` built in `1.31s`).

---

## 10. Remaining Limitations & Local Verification Instructions
- **Visual Admin UI:** The `/admin` console UI will be implemented in **Phase 4.5.3**.
- **Verify Locally:**
  1. Start PostgreSQL and run `cd backend && .venv/bin/alembic upgrade head`.
  2. Provision your admin account: `cd backend && .venv/bin/python -m app.cli create-admin`.
  3. Start backend (`cd backend && .venv/bin/uvicorn app.main:app --reload`) and frontend (`cd frontend && npm run dev`), register a student at `/register`, and verify approval/cohort/recovery via `/docs` or `curl` using your admin session cookie.
