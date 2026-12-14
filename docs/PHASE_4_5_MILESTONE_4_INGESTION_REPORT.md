# MOTION — Phase 4.5.4: Multi-Source Email Ingestion & Administrative Source Management Report

**Date:** 2026-12-14  
**Status:** Completed; Phase 4.5.5 and Phase 5 have **not** been started.

---

## 1. Architecture & Reusable Ingestion Components
Both ingestion sources feed the same `SourceMessage` -> `jobs` (`process_source_message`) -> `IntelligencePipelineService` (`email_normalization` -> `sender_filtering` -> `deduplication` -> `classification_extraction` -> `validation_privacy`) -> `AnnouncementCandidate` -> `/admin/moderation` workflow:
- **Microsoft Graph (`ingestion_sync/service.py`):** Admin-only delegated `Mail.Read` bounded/delta sync with `mail_connection_id` set and `ingestion_source_type="microsoft_graph"`.
- **Manual Email Import (`ingestion_sync/manual_import_service.py` + `email_parser.py`):** Admin-only `.eml`/`.msg` batch upload creating `SourceMessage` rows with `mail_connection_id=None`, `ingestion_source_type="manual_import"`, and `import_batch_id` pointing to `ImportBatch` (no fake `MailConnection` records).

---

## 2. Files Created and Modified
**Backend**
- Created [20261214_0006_manual_import_batches.py](file:///Users/ajterminator45/Desktop/MOTION/backend/alembic/versions/20261214_0006_manual_import_batches.py) — migration `0006_manual_import_batches`.
- Modified [pyproject.toml](file:///Users/ajterminator45/Desktop/MOTION/backend/pyproject.toml) — added `python-multipart` and `extract-msg`.
- Modified [config.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/core/config.py) — added `import_max_files_per_batch` (25), `import_max_file_bytes` (5 MB), `import_max_batch_bytes` (25 MB).
- Modified [ingestion_sync/models.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/ingestion_sync/models.py) — added `ImportBatch` and updated `SourceMessage` (`mail_connection_id` nullable, provenance check constraint, partial unique indexes).
- Created [email_parser.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/ingestion_sync/email_parser.py) & [manual_import_service.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/ingestion_sync/manual_import_service.py) & [import_router.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/ingestion_sync/import_router.py).
- Modified [deduplication/service.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/deduplication/service.py) & [classification_extraction/pipeline.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/classification_extraction/pipeline.py) — institution-scoped deduplication and manual-import moderation gating (never auto-publishes).
- Modified [background_jobs/worker.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/background_jobs/worker.py) — imported all ORM models into metadata, added safe rollback on exception, and reconciled `ImportBatch` stats after each job.
- Modified [announcements_moderation/admin_moderation.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/announcements_moderation/admin_moderation.py) — blocked `personal_only`/`private_student_notice` candidates from BOTH `PUBLIC` and `COHORT` visibility (on publish and later announcement edits).
- Modified [mail_connections/router.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/modules/mail_connections/router.py) & [main.py](file:///Users/ajterminator45/Desktop/MOTION/backend/app/main.py) — restricted `mail_connections` to `admin`, added `GET /api/v1/mail-connections/status`, and mounted `import_router`.
- Created [test_phase4_5_4_ingestion.py](file:///Users/ajterminator45/Desktop/MOTION/backend/tests/test_phase4_5_4_ingestion.py).

**Frontend**
- Modified [admin.ts](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/api/admin.ts), [AdminShell.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/components/layout/AdminShell.tsx), [App.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/App.tsx), and [App.test.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/App.test.tsx).
- Created [AdminSourcesPage.tsx](file:///Users/ajterminator45/Desktop/MOTION/frontend/src/pages/admin/AdminSourcesPage.tsx) (`/admin/sources`).

---

## 3. Database Backup & Migration Results
- **Pre-migration backup:** `/Users/ajterminator45/.gemini/antigravity/brain/46a8ebd7-a3ee-449c-808f-329d56551f40/scratch/motion_pre_4_5_4.sql` (`65K`).
- **Migration `0006_manual_import_batches`:** Verified `alembic upgrade head`, `alembic downgrade -1`, and re-upgrade to `0006_manual_import_batches (head)`. Downgrade refuses to run if manual-imported `source_messages` exist (`mail_connection_id IS NULL`) rather than silently deleting data.

---

## 4. Manual Import API Contracts
- `POST /api/v1/admin/imports` (`require_roles("admin")`, `require_csrf`, `202 Accepted`) — multipart `files` upload -> `ImportBatchResponse`.
- `GET /api/v1/admin/imports` (`require_roles("admin")`) — list batches newest-first.
- `GET /api/v1/admin/imports/{batch_id}` (`require_roles("admin")`) — reconcile and return batch + per-file statuses.
- `POST /api/v1/admin/imports/{batch_id}/retry` (`require_roles("admin")`, `require_csrf`) — reset failed `jobs` to `pending` idempotently.

---

## 5. Parsing & Upload Safety Controls
- Validates extensions (`.eml`, `.msg` only), magic bytes (OLE2 header required for `.msg`, rejected for `.eml`), non-empty body, and size/count limits (`413` on excess).
- Strips `\x00` null bytes, skips binary attachments (`attachment` disposition), never executes macros or fetches embedded links, and relies on existing HTML sanitization (`normalize_email`).

---

## 6. Deduplication Behavior Across Sources
- **Exact File SHA-256:** Partial unique index `(institution_id, source_file_sha256) WHERE source_file_sha256 IS NOT NULL` skips identical uploads in the same batch or across separate batches.
- **Content Fingerprint:** `has_processed_content_duplicate()` checks `institution_id` + `content_fingerprint` across both Graph and manual imports before LLM extraction.
- **Canonical Announcement:** `find_matching_announcement()` merges matching candidates into existing `Announcement` records via `AnnouncementSource` on moderation publication.

---

## 7. Background-Job & Import Progress Behavior
- Uploaded files enqueue `process_source_message` jobs in PostgreSQL `jobs` (`SELECT ... FOR UPDATE SKIP LOCKED`).
- `worker.py` reconciles `ImportBatch` counters (`processed_count`, `filtered_count`, `duplicate_count`, `failed_count`, `candidates_created_count`, `status`, and per-file `file_results_json` statuses) idempotently.

---

## 8. Privacy & Moderation Verification
- Manual imports always stop at `AnnouncementCandidate` (`review_status="pending"`) and never auto-publish.
- `personal_only` and `private_student_notice` candidates are blocked (`400`) from `PUBLIC` and `COHORT` visibility both at publication and on subsequent `PATCH /api/v1/admin/announcements/{id}`.

---

## 9. Microsoft Graph Configuration Behavior
- `GET /api/v1/mail-connections/status` returns `{ configured, mock_mode, has_connection }`. When Entra credentials are absent or placeholders, `/admin/sources` honestly displays `Entra Unconfigured`.

---

## 10. Admin Source-Management & E2E Screenshots
- `/admin/sources` light mode: `/Users/ajterminator45/.gemini/antigravity/brain/615c4a37-48a8-4065-8693-68d56e832663/browser_sandbox/screenshots/step_16_shot_1.png`
- `/admin/sources` dark mode: `/Users/ajterminator45/.gemini/antigravity/brain/615c4a37-48a8-4065-8693-68d56e832663/browser_sandbox/screenshots/step_18_shot_1.png`
- Import Batch Details drawer (`extracted`, `duplicate`, `filtered`): `/Users/ajterminator45/.gemini/antigravity/brain/615c4a37-48a8-4065-8693-68d56e832663/browser_sandbox/screenshots/step_74_shot_1.png`
- Student `/announcements` after moderation publish: `/Users/ajterminator45/.gemini/antigravity/brain/615c4a37-48a8-4065-8693-68d56e832663/browser_sandbox/screenshots/step_82_shot_1.png`
- Duplicate re-upload drawer: `/Users/ajterminator45/.gemini/antigravity/brain/615c4a37-48a8-4065-8693-68d56e832663/browser_sandbox/screenshots/step_91_shot_1_reupload_duplicate_drawer.png`

---

## 11. Test, Lint & Build Results
- **Backend Ruff (`cd backend && .venv/bin/ruff check app tests`)**: `All checks passed!`
- **Backend Pytest (`cd backend && .venv/bin/pytest -v`)**: **51 passed, 0 failed, 0 skipped**
- **Frontend Vitest (`cd frontend && npm test`)**: **14 passed, 0 failed, 0 skipped**
- **Frontend TypeScript (`cd frontend && npx tsc -b`) & Vite Build (`cd frontend && npm run build`)**: Passed (`dist/` built in `1.45s`).

---

## 12. Synthetic E2E Import Results
1. Uploaded 3 synthetic `.eml` files (`synthetic_hack.eml`, `synthetic_hack_dup.eml`, `synthetic_irrelevant.eml`) at `/admin/sources`.
2. Background worker (`LLM_PROVIDER=mock`) processed the batch to `completed`: `submitted=3`, `duplicate=1` (`synthetic_hack_dup.eml`), `filtered=1` (`synthetic_irrelevant.eml`), `candidates_created=1` (`synthetic_hack.eml` -> `"Synthetic E2E Winter Hackathon 2027"`).
3. Admin published the candidate in `/admin/moderation`; approved student saw it in `/announcements`.
4. Admin re-uploaded `synthetic_hack.eml`; it was immediately marked `duplicate` (`candidates_created=0`).

---

## 13. Exact Local Run Commands (Including Worker)
```bash
# Terminal 1: Backend API
cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2: PostgreSQL Background Worker
cd backend && LLM_PROVIDER=mock .venv/bin/python -m app.modules.background_jobs.worker

# Terminal 3: Frontend Dev Server
cd frontend && npm run dev
```

---

## 14. Remaining Limitations & Pilot-Readiness Requirements
- Live Microsoft Graph synchronization remains unconfigured pending college IT Entra app approval; manual `.eml`/`.msg` batch import is ready as the primary institutional ingestion path.
- **Phase 4.5.5** (end-to-end verification & pilot readiness) and **Phase 5** have not been started.
