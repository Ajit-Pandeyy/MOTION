# MOTION — Phase 5.2.1 Security Hardening & Technical Closeout Report

**Date:** 2026-12-20  
**Milestone:** Phase 5.2.1 — Security Hardening & Technical Closeout  
**Database Revision:** `0007_media_assets` (no new schema migration required)

---

## 1. Dependency Vulnerability Remediation

### Frontend (`frontend/`)
- **Before (`npm audit`):** 6 vulnerabilities (`3 moderate, 3 critical`) in `devDependencies` rooted at `vitest@^2.1.8`:
  - `vitest` (`<=4.1.10`, `GHSA-5xrq-8626-4rwp` critical, `GHSA-82fw-gwwq-j7x9` moderate)
  - `@vitest/mocker` (`<=4.1.11`, `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8` moderate)
  - `tinypool` (`<=2.1.1`, `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr` critical)
  - `vite` (`<=6.4.5` nested inside `vitest`/`vite-node`, `GHSA-p4f5-76q4-ffq7` critical + moderate/low advisories)
  - `vite-node` (`<=2.2.0-beta.2`, via `vite`)
  - `esbuild` (`<=0.24.2` nested inside `vitest`/`vite-node`, `GHSA-67mh-4wv8-2f99` moderate)
- **Remediation:** Upgraded `vitest` to `^4.1.12` (regenerating `frontend/package-lock.json`) and updated two `globalThis.fetch` spy wrappers in `frontend/src/App.test.tsx` for Vitest 4 compatibility.
- **After:**
  - `npm audit` (full): **`0 vulnerabilities`** (`0` critical, `0` high, `0` moderate, `0` low).
  - `npm audit --omit=dev` (production runtime): **`0 vulnerabilities`** (`11` prod dependencies).

### Backend (`backend/`)
- **Before (`pip-audit` via isolated `/tmp/audit-venv`):** 85 known vulnerabilities across 3 packages:
  - `cryptography 46.0.7` (7 advisories, including `GHSA-537c-gmf6-5ccf`, `PYSEC-2026-3552..3554`)
  - `pillow 11.3.0` (76 advisories, including `PYSEC-2026-2249..2257`, `PYSEC-2026-3451..3496`, `PYSEC-2026-4326..4363`, `CVE-2026-*`, `GHSA-78g4-xqwv-q3g8`)
  - `pytest 8.4.2` (dev dependency, `PYSEC-2026-1845`)
- **Remediation:** Updated bounds in `backend/pyproject.toml` and upgraded to `cryptography 51.0.1`, `pillow 13.0.0`, `pytest 9.2.0`, and compatible `pytest-asyncio`. `pip-audit` was executed from an isolated temporary venv (`/tmp/audit-venv`, subsequently removed) to keep scanning tools out of production dependencies.
- **After (`pip-audit`):** **`No known vulnerabilities found`**.

---

## 2. Data Retention & Account Deletion Lifecycle

### Active Retention Enforcement (`RetentionService`)
- Added `backend/app/modules/ingestion_sync/retention_service.py`, admin endpoint `POST /api/v1/admin/maintenance/retention-cleanup` (`require_roles("admin")`, `require_csrf`), and CLI `python -m app.cli retention-cleanup [--execute] [--days N]`.
- Defaults to `dry_run=True` and `SOURCE_RETENTION_DAYS=90`.
- **Preserves Canonical Data & Approved Posters:** Expired `SourceMessage` rows with `AnnouncementSource`, `AnnouncementCandidate`, or `ExtractionRun` provenance have their `raw_body_text`, `normalized_text`, `extracted_urls_json`, `sender_name`, and `original_filename` scrubbed (`None`/`[]`) idempotently without deleting canonical announcements or approved `AnnouncementMedia`.
- **Deletes Unlinked Expired Messages & Unreferenced Media:** Unlinked expired `SourceMessage` rows and unreferenced `MediaAsset` records (plus disk files via `LocalMediaStorage.delete`) are deleted safely and recorded in `AuditLog` (`retention_cleanup_executed`).

### Suspension vs. Deactivation vs. Permanent Account Deletion
- **Suspension (`account_status="suspended"`):** Temporary reversible admin hold; increments `session_version` to revoke active sessions while preserving profile/bookmarks.
- **Deactivation (`POST /api/v1/profile/deactivate`):** Soft disablement (`is_active=False`, `session_version += 1`), revoking sessions and clearing cookies.
- **Permanent Deletion (`DELETE /api/v1/profile/account`):** Requires password confirmation (`verify_password(current_user.password_hash, payload.password)`) + CSRF; permanently deletes `User` and cascaded owned records (`UserProfile`, `Bookmark`, `PasswordResetToken`, `MailConnection`) while writing an anonymized `AuditLog` (`user_account_permanently_deleted`) without PII.

---

## 3. Production Configuration & Security Regression Coverage

- **Extended `validate_production_settings()` (`backend/app/core/config.py`)** and wired it into both `create_app()` lifespan (`main.py`) and `run_worker_loop()` (`worker.py`):
  - Enforces `SECRET_KEY` and `CSRF_SECRET` >= 24 chars and non-placeholder, `TOKEN_ENCRYPTION_KEY` non-placeholder, `SESSION_COOKIE_SECURE=true`, `APP_DEBUG=false`, explicit `https://` `FRONTEND_ORIGIN` and `BACKEND_BASE_URL`, non-dev `DATABASE_URL` password, and `LLM_PROVIDER != "mock"`.
  - Explicitly allows manual `.msg`/`.eml` import operation without Microsoft Graph credentials.
- **New Security Regression Suite (`backend/tests/test_phase5_2_1_security.py`):** Verified production config validation, `RetentionService` dry-run/execute/idempotency/poster preservation, password-confirmed permanent account deletion, attachment filename path-traversal sanitization (`../../etc/passwd` -> `passwd`), spoofed `.png` rejection, pixel decompression-bomb rejection, and remote HTTP image non-fetching.

---

## 4. Documentation Reconciliation

- Fixed `/updates` -> `/announcements` route references in `docs/PRODUCT_DEMO_RUNBOOK.md`.
- Updated `docs/DATA_PRIVACY_AND_GOVERNANCE.md` and `docs/SECURITY_PRIVACY.md` to document active `RetentionService` enforcement and suspension vs. deactivation vs. permanent deletion.
- Reconciled source email counts vs. extracted announcement counts in `docs/INTELLIGENCE_EVALUATION_REPORT.md` using `generate_eval_viewer.py` (**27** evaluated source emails [`11` real + `16` synthetic] -> **36** extracted announcement candidates [`23` real, `13` synthetic], with **4** source emails filtered/deduplicated).

---

## 5. Files Modified / Created

- **Modified:** `frontend/package.json`, `frontend/package-lock.json`, `frontend/src/App.test.tsx`, `backend/pyproject.toml`, `backend/app/core/config.py`, `backend/app/modules/background_jobs/worker.py`, `backend/app/modules/admin/router.py`, `backend/app/modules/users_institutions/router.py`, `backend/app/cli.py`, `backend/tests/test_phase5_2_readiness.py`, `docs/PRODUCT_DEMO_RUNBOOK.md`, `docs/DATA_PRIVACY_AND_GOVERNANCE.md`, `docs/SECURITY_PRIVACY.md`, `docs/INTELLIGENCE_EVALUATION_REPORT.md`, `docs/IMPLEMENTATION_PLAN.md`.
- **Created:** `backend/app/modules/ingestion_sync/retention_service.py`, `backend/tests/test_phase5_2_1_security.py`, `docs/PHASE_5_2_1_SECURITY_HARDENING_REPORT.md`.
- **Migrations:** None required (`0007_media_assets` remains head).

---

## 6. Before & After Verification Results

| Check | Before (Phase 5.2) | After (Phase 5.2.1) |
|---|---|---|
| **Backend Ruff** | `All checks passed!` | **`All checks passed!`** |
| **Backend Pytest (`RUN_PG_TESTS=1`)** | `61 passed, 0 failed` | **`65 passed, 0 failed`** |
| **Frontend Vitest** | `18 passed` (Vitest 2.1.9) | **`18 passed, 0 failed`** (Vitest 4.1.12) |
| **TypeScript & Vite Build** | Passed | **Passed** (`CSS 53.18 kB`, `JS 490.24 kB`) |
| **Frontend `npm audit` (Full / Prod)** | `6` dev vulns / `0` prod | **`0` / `0` vulnerabilities** |
| **Backend `pip-audit`** | `85` vulns in 3 packages | **`0` vulnerabilities (`No known vulnerabilities found`)** |
| **Browser Smoke Test (`1440x900`)** | Verified | **Passed** (Public `/`, student `/dashboard`, `/announcements`, `/saved`, `/profile` with `Admin Console` hidden; admin `/admin`, `/approvals`, `/moderation`, `/sources`, `/audit-logs`; `0` console errors, `0` horizontal overflow) |

---

## 7. Remaining Deployment Blockers

1. Institutional IT sign-off (`IT-1` HTTPS host/domain, `IT-2` authorized institutional sender sources, `IT-3` cohort consent & retention policy).
2. Managed HTTPS termination (`SESSION_COOKIE_SECURE=true`), process supervision (`systemd` / container restart policy) for `uvicorn` and `worker`, and scheduled encrypted PostgreSQL + `media_storage` backups.
3. Redis/distributed rate limiting before scaling beyond a single API worker process.
4. Optional `IT-4`/`IT-5` Entra ID app registration if live Microsoft Graph sync is enabled later.
