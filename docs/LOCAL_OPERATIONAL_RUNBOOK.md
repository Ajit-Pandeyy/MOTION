# MOTION — Local Operational Runbook

## 1. Architecture Overview (Current Pilot Mode)
MOTION currently operates independently of live Microsoft Graph using **administratively authorized manual `.msg` and `.eml` imports** (`LLM_PROVIDER=none`, deterministic extraction).

- **Student Authentication:** Email/password registration restricted to `@abes.ac.in` with Argon2id hashing, manual administrator approval (`pending_approval` → `approved`), HTTP-only signed session cookies, and CSRF protection. Students never grant access to personal Outlook mailboxes.
- **Ingestion:** Admins upload `.msg` or `.eml` files in `/admin/sources`. FastAPI (`uvicorn`) parses text and embedded/attached images (`MediaService`), stores `SourceMessage` + `SourceMessageMedia`, and enqueues `process_source_message` jobs in PostgreSQL (`jobs`).
- **Background Worker:** `python -m app.modules.background_jobs.worker` claims jobs via `FOR UPDATE SKIP LOCKED`, runs normalization, filtering, PII redaction, deterministic extraction, deduplication, and `CandidateMedia` attachment.
- **Future Microsoft Graph Integration (Pending IT Approval):** MSAL auth-code (`Mail.Read` delegated, admin-only) and bounded/delta sync are implemented and mocked-tested, awaiting institutional Entra ID app registration (`MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `MICROSOFT_TENANT_ID`). Live Graph sync has **not** been verified yet.

---

## 2. Environment & Dependencies
- **PostgreSQL 16** via Docker Desktop (`docker-compose.yml`, container `motion-postgres`).
- **Backend:** Python 3.14 virtualenv in `backend/.venv/` (`pip install -e ".[dev]"`).
- **Frontend:** Node.js + npm (`cd frontend && npm install`).
- **Configuration (`backend/.env`):** Copy `.env.example` with placeholders replaced locally (`DATABASE_URL`, `SECRET_KEY`, `CSRF_SECRET`, `TOKEN_ENCRYPTION_KEY`, `LLM_PROVIDER=none`, `MEDIA_STORAGE_DIR=media_storage`). Never commit `.env`. When `APP_ENV=production`, `validate_production_settings()` refuses startup if `SECRET_KEY`, `CSRF_SECRET`, or `TOKEN_ENCRYPTION_KEY` use placeholder/dev defaults, if `SESSION_COOKIE_SECURE=false`, or if `APP_DEBUG=true`.

---

## 3. Startup & Shutdown Commands

### Start PostgreSQL & Apply Migrations
```bash
docker compose up -d postgres
cd backend && .venv/bin/alembic upgrade head
```

### Provision an Administrator (First-Time Setup)
```bash
cd backend && .venv/bin/python -m app.cli create-admin
```
*(Interactive prompt for institutional email, full name, institution slug `abes`, and masked password.)*

### Start Backend API (Auto-Reload Enabled)
```bash
cd backend && .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Start Background Worker (NO Auto-Reload)
```bash
cd backend && .venv/bin/python -m app.modules.background_jobs.worker
```
> **Important:** Unlike `uvicorn --reload`, the background worker **does not auto-reload** when Python files change. Whenever backend pipeline, parser, or media code is updated, stop the worker (`Ctrl+C`) and restart it!

### Start Frontend Dev Server (Auto-Reload Enabled)
```bash
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 4. Health, Readiness & Verification Commands
- **Health & Readiness:**
  - `curl -sS http://127.0.0.1:8000/api/v1/health` → `{"status":"ok",...}`
  - `curl -sS http://127.0.0.1:8000/api/v1/health/ready` → `{"status":"ready","database":"connected"}`
  - Via Vite proxy: `curl -sS http://127.0.0.1:5173/api/v1/health/ready`
- **Backend Lint & Tests:**
  ```bash
  cd backend && .venv/bin/ruff check app tests && .venv/bin/pytest -v
  ```
- **Frontend Tests, Typecheck & Build:**
  ```bash
  cd frontend && npm test && npx tsc -b && npm run build
  ```

---

## 5. Administrative Workflows
- **Importing Emails:** `/admin/sources` → drag-and-drop `.msg`/`.eml` files, confirm institutional authorization, and submit.
- **Media Backfill:** `/admin/sources` → **Media Backfill (Enrich Existing Emails)** to attach posters to previously imported `SourceMessage` records without creating duplicate candidates or announcements.
- **Candidate Moderation & Re-evaluation:** `/admin/moderation` → click **Review & Moderate**; use **Re-evaluate** on pending candidates to re-run deterministic extraction + sync missing `CandidateMedia` (preserving existing media selections); explicitly select posters in **Extracted Media** and set **Primary poster** before publishing.
- **Published Announcement Media:** `/admin/announcements` → click **Media (N)** to attach, remove, or change primary posters.

---

## 6. Backup & Restoration
> **Never restore directly over an active database without taking a fresh backup first.**

### Create Backups
```bash
docker exec motion-postgres pg_dump -U motion -d motion > motion_backup.sql
tar -czf media_storage_backup.tar.gz -C backend media_storage
```

### Restore into an Isolated Verification Database
```bash
docker exec motion-postgres psql -U motion -d postgres -c "CREATE DATABASE motion_restore_test;"
docker exec -i motion-postgres psql -U motion -d motion_restore_test < motion_backup.sql
tar -xzf media_storage_backup.tar.gz -C /tmp/restore_media_check
```

---

## 7. Troubleshooting & Production Blockers
- **Jobs stuck in `queued` or `failed`:** Verify `python -m app.modules.background_jobs.worker` is running; inspect `jobs` table for `status`, `attempts`, `last_error`; restart worker after code changes.
- **Pending candidate missing extracted poster:** Confirm `uvicorn` and `worker` are running updated code, or run **Media Backfill** in `/admin/sources` / **Re-evaluate** in `/admin/moderation`.
- **Production Blockers (before external deployment):** Institutional IT approval, live Microsoft Entra registration, HTTPS + `SESSION_COOKIE_SECURE=true`, managed PostgreSQL + persistent object/volume storage for `media_storage`, Redis/distributed rate limiting (current limiter is in-memory per-process), monitoring/alerting, and institutional retention/deletion policies.
