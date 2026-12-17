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

## 7. Corrective Patch — IMLC 2026 `.msg` Media & Competition Classification
During manual verification of `Opportunity to Participate in International Machine Learning Competition (IMLC) 2026.msg`, two issues were diagnosed and resolved:
1. **Missing Extracted Poster in Moderation Drawer (Root Cause & Fix):**
   - **Root Cause:** `parse_msg_bytes` and `MediaService` already extracted and stored the embedded `image.png` (`438,407` bytes, `773 × 1280` px) into `source_message_media` (`sm_count = 1`), but the long-running background worker process (`python -m app.modules.background_jobs.worker`, started prior to Phase 4.5.4.3) did not have `--reload` and executed pre-4.5.4.3 `pipeline.py` code without `attach_source_media_to_candidates`, leaving `candidate_media` empty (`0` rows).
   - **Fixes:** Hardened `_is_eligible_image_candidate` in `email_parser.py` to strip `\x00` null bytes from raw MIME types; updated `AdminModerationService.get_candidate` in `admin_moderation.py` to automatically sync missing `CandidateMedia` rows (`is_selected=False`) from `SourceMessageMedia` if present; and added `POST /api/v1/admin/candidates/{candidate_id}/re-evaluate` (plus a **Re-evaluate** action in `AdminModerationPage.tsx`).
2. **Competition Classification (`miscellaneous` -> `hackathons_competitions`):**
   - **Root Cause:** `classify_category_rule` in `llm_adapter.py` only checked a narrow list of hackathon keywords and missed machine learning competitions, datathons, competitive programming contests, AI/innovation challenges, and participation-intent competition notices. Additionally, `"intern" in lower` inside the `student_achievements` branch matched `"international"`, mis-tagging `"International ... Competition"` wins as `internship_offer`.
   - **Fix:** Expanded `classify_category_rule` to recognize ML competitions (`ml_competition`), datathons, coding/competitive programming contests (`coding_competition`), and innovation/technical competitions (`competition`) with evidence-supported tags, while using word-boundary `\bintern(ship|s)?\b` and expanded achievement-win phrases (`won 1st`, `won first`, `winner of`, `bagged`, `runner-up`, `secured rank`) so competition results stay in `student_achievements`.
3. **Existing Candidate Repair & Verification:**
   - Re-evaluated the existing pending IMLC 2026 candidate (`71b803a7-e3cf-4c56-83a6-52869b94a328`) without creating duplicate records: updated to `hackathons_competitions` / `ml_competition` (`['machine-learning', 'competition']`), attached `image.png` (`773 × 1280`, `is_selected=False`), and left `review_status="pending"`.
   - Re-ran all 12 real `.msg` samples locally, confirming IMLC 2026 extracts `1` image and classifies as `hackathons_competitions` / `ml_competition` with zero regressions on the other 11 samples.
   - **Verification:** `ruff check app tests` (0 errors), `pytest -v` (`58 passed`), `vitest run` (`17 passed`), `tsc -b && vite build` passed, and authenticated browser verification on `/admin/moderation` confirmed `Hackathons & Competitions`, `ml_competition`, and the `image.png` (`773 × 1280 px`) poster thumbnail rendered cleanly.

## 8. Next Phase
Phase 4.5.4.3 is complete. Stopping here before **Phase 4.5.5** as instructed.
