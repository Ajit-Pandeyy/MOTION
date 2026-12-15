# MOTION — Phase 4.5.4.3 Report: Visual Announcements, Original Email Poster Extraction & Protected Media Management

## 1. Real `.msg` Attachment Audit (`SDP/sample_emails/real_emails/`)
Inspected all 11 real `.msg` samples locally using `extract-msg` (no raw message bodies or images committed to Git, no external LLM calls):
- **Sample 1:** `0` attachments (`cid_in_html=False`).
- **Sample 8:** `2` `.pdf` attachments only (`0` images).
- **Samples 2, 3, 4, 5, 6, 7, 9, 10, 11:** `10` image attachments total (`.png`, `.jpg`, `.jpeg`, sizes ranging from `106,741` to `1,802,003` bytes, all carrying `cid` metadata and `\x00` null bytes in filenames; 7 with `cid:` references in HTML; 8 with external `<img>` URLs that must never be fetched).

## 2. Database Schema & Migration (`0007_media_assets`)
Added `backend/alembic/versions/20261215_0007_media_assets.py` introducing 4 relational tables:
- `media_assets`: institution-scoped deduplicated image metadata (`sha256`, `storage_key`, `content_type`, `file_size`, `width`, `height`, `is_likely_non_content`).
- `source_message_media`: provenance links from `source_messages` to `media_assets` (`original_filename`, `content_id`, `ingestion_source_type`, `display_order`).
- `candidate_media`: moderation selection staging (`is_selected`, `is_primary`, `display_order`) — defaults to `is_selected=False`.
- `announcement_media`: approved media links on canonical `announcements` (`moderation_status`, `approved_by_user_id`, `is_primary`, `display_order`).

Verified `alembic upgrade head`, `alembic downgrade -1`, and `alembic upgrade head` against local PostgreSQL (`0007_media_assets (head)`).

## 3. Email Media Extraction & Secure Pillow Validation
- Extended `backend/app/modules/ingestion_sync/email_parser.py` (`parse_eml_bytes` and `parse_msg_bytes`) to extract eligible JPEG, PNG, and WebP attachments/inline images, stripping `\x00` null bytes and `<>` around Content-IDs while ignoring `.pdf`, `.svg`, `.exe`, and external `http(s)` images.
- Added `backend/app/modules/media/storage.py` (`MediaStorageProtocol`, `LocalMediaStorage` backed by gitignored `backend/media_storage/`) and `backend/app/modules/media/service.py` (`MediaService`) using Pillow (`11.3.0`) to:
  - Validate actual image bytes, enforce `media_max_image_bytes` (`10 MB`), `media_max_pixels` (`25M`), `media_max_dimension` (`6000`), and `media_max_images_per_message` (`10`).
  - Strip EXIF/metadata via safe decoding and re-encoding.
  - Deduplicate stored blobs by SHA-256 content hash per institution.
  - Flag likely logos/signatures (`is_likely_non_content`) conservatively using geometry/size heuristics.
- Wired extraction into `ManualImportService.ingest_batch` (failure-isolated so media errors never block text import) and `IntelligencePipelineService.process_source_message` (`attach_source_media_to_candidates`), plus `app/modules/background_jobs/worker.py`.

## 4. Protected Media Serving & Moderation APIs
- `GET /api/v1/media/{media_id}` (`backend/app/modules/media/router.py`): requires approved authenticated session (`get_current_user`), enforces `institution_id` isolation, permits `admin`/`moderator` preview for moderation, and restricts students to `AnnouncementMedia(moderation_status="approved")` linked to `published` announcements passing `PUBLIC`/`COHORT`/`PERSONAL` visibility rules. Serves with `Cache-Control: private, no-store` and `X-Content-Type-Options: nosniff`.
- `PUT /api/v1/admin/candidates/{id}/media` and `PublishCandidateRequest` (`selected_media_ids`, `primary_media_id`) in `admin_moderation.py`: moderators explicitly choose which extracted images publish with a candidate; unmoderated images are never auto-published.
- `GET /api/v1/admin/announcements/{id}/media` & `PUT /api/v1/admin/announcements/{id}/media`: manage approved posters on already-published announcements with `AuditLog` tracking.
- `POST /api/v1/admin/imports/enrich-media` (`import_router.py`): idempotent media backfill for previously imported `.msg`/`.eml` files without creating duplicate `SourceMessage`, `AnnouncementCandidate`, or `Announcement` records.
- Extended `AnnouncementSummaryResponse` and `AnnouncementQueryService` (`load_announcement_media_map`) so student feeds, details, bookmarks, and recommendations include approved `media` metadata.

## 5. Frontend Integration
- **Student UI:** Subtle poster availability badge (`Poster` / `N posters`) on `AnnouncementCard.tsx`, and primary poster (`object-contain`, aspect-ratio preserved), multi-image gallery thumbnails, full-size lightbox viewer, and error fallback in `AnnouncementDetailModal.tsx`.
- **Admin UI:** Reusable `MediaPickerSection.tsx` integrated into `AdminModerationPage.tsx` (**Extracted Media** with non-content badges, preview, select, set primary) and `AdminAnnouncementsPage.tsx` (**Manage Announcement Media** modal); **Media Backfill (Enrich Existing Emails)** uploader added to `AdminSourcesPage.tsx`.

## 6. Verification Results
- **Backend Ruff:** `cd backend && .venv/bin/ruff check app tests` -> `All checks passed!`
- **Backend Pytest:** `cd backend && .venv/bin/pytest -v` -> `56 passed` (including `tests/test_phase4_5_4_3_media.py` and `test_postgres_skip_locked_concurrent_workers_and_retries`).
- **Frontend Tests:** `cd frontend && npm test` -> `17 passed` (`src/App.test.tsx`).
- **Frontend TypeScript & Build:** `cd frontend && npx tsc -b && npm run build` -> passed.
- **Browser Verification:** Verified `/` and `/login` in both dark and light themes at `1440×900` (`http://127.0.0.1:5174/`) with zero console errors and zero horizontal overflow.

## 7. Next Phase
Phase 4.5.4.3 is complete. Stopping here before **Phase 4.5.5** as instructed.
