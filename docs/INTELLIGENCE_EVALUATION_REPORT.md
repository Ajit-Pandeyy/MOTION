# MOTION — Intelligence Evaluation Report (Phase 3.5)

**Date:** 2026-12-14  
**Evaluator:** Deterministic Baseline (`DeterministicFallbackExtractor` + `FilterPolicy` + `normalize_email` + `redact_pii`)  
**Dataset:** 27 total emails (**11 real** `.msg` college emails + **16 synthetic** evaluation cases)  
**External Paid LLM Calls Made:** **0** (all real emails kept local and never transmitted externally)

---

## 1. PostgreSQL-Backed Validation Results
- **Database & Migrations:** Local PostgreSQL container verified healthy; `alembic current` confirmed at `0001_initial (head)`.
- **Concurrent Worker (`FOR UPDATE SKIP LOCKED`) & Retries:** `test_postgres_skip_locked_concurrent_workers_and_retries` **PASSED** against local PostgreSQL (`motion` DB) — two concurrent worker threads claimed distinct jobs with zero double-claiming, and `fail_job()` / `complete_job()` verified exponential backoff and completion.
- **Subcategory Schema & Migration (`0002_subcategory`):**
  - Added `subcategory` (`String(64)`, nullable, indexed) to `AnnouncementCandidate` and `Announcement` ORM models and `IntelligencePipelineService`.
  - Created [20261214_0002_taxonomy_subcategory.py](file:///Users/ajterminator45/Desktop/MOTION/backend/alembic/versions/20261214_0002_taxonomy_subcategory.py) with safe legacy category mapping (`open_source` → `career_opportunities` + `subcategory='open_source'`, etc.).
  - Verified `upgrade` and `downgrade` cleanly via `test_alembic_0002_upgrade_and_downgrade_with_legacy_mapping` in an isolated test DB. *(Not yet applied to the live `motion` PostgreSQL DB pending your explicit approval.)*

---

## 2. Before / After Regression Results

| Case | Before (Phase 3 Baseline) | After (Phase 3.5 Fix) |
|---|---|---|
| `REAL-01` (Hackathon digest) | Split into **20** fragments; sections fell back to `miscellaneous` | Split into **exact 13** unique hackathons; all classified `hackathons_competitions` |
| `REAL-06` (`MAKEATHON 9.0`) | Misclassified as `workshops_events` | Classified as `hackathons_competitions` |
| `REAL-05` & `REAL-11` (Dates) | `deadline_at=None` for `28 December 2026` & `10th December, 2026` | Human-readable `DD Month YYYY` parsed (`2026-12-28`, `2026-12-10`); explicit deadline lines prioritized; missing years never invented |
| `SYN-08` (`Fwd:` copy of `SYN-03`) | Not caught as exact duplicate due to `Fwd:` & header lines | Caught as exact `content_fingerprint` duplicate of `SYN-03` (`llm_invoked=False`) |

---

## 3. Dataset Evaluation Summary (27 Samples)

- **Relevance Filtering:** **27 / 27 (100%)** (`SYN-11` OTP and `SYN-12` newsletter filtered out with zero LLM calls).
- **Primary Category Accuracy:**
  - **Real Emails (`11`):** **11 / 11 (100%)** (`REAL-01`..`REAL-11`).
  - **Synthetic Emails (`14` relevant):** **14 / 14 (100%)** (`SYN-01`..`SYN-10`, `SYN-13`..`SYN-16`).
- **Multi-Announcement Extraction:**
  - `REAL-01`: **13 / 13** unique hackathons extracted.
  - `SYN-06`: **2 / 2** extracted (`workshops_events` + `internships_placements`).
  - `REAL-07`: **1 / 1** (numbered objectives not falsely split).
- **Source Emails vs. Extracted Announcements (Recalculated):**
  - **27** evaluated source emails (`11` real + `16` synthetic) → **36** extracted announcement candidates (`23` from real emails, `13` from synthetic emails), with **4** source emails producing `0` candidates (`SYN-11`, `SYN-12` filtered; `SYN-07`, `SYN-08` deduplicated). *(Note: a 12th real `.msg` sample, IMLC 2026, was added later in Phase 4.5.4.3 and verified separately.)*
- **Deduplication:** Both cross-sender duplicate (`SYN-07` → `SYN-01`) and forwarded duplicate (`SYN-08` → `SYN-03`) detected before extraction.
- **Privacy & PII Redaction:** University roll numbers (`2300321540120`, `2400321540160`, `BT22CSE042`), personal emails, and phone numbers redacted before LLM adapter invocation; all processed items remain `visibility="PERSONAL"` and `review_status="private_only"`.

---

## 4. Local Intelligence Evaluation Viewer
To generate and open the local-only static HTML viewer (gitignored, zero external calls):
```bash
cd backend && .venv/bin/python scripts/generate_eval_viewer.py
open ../SDP/sample_emails/normalized_real/eval_viewer.html
```

---

## 5. Known Remaining Limitations (Updated Phase 3.6)
1. **Event Date vs. Deadline Distinction:** Resolved in Phase 3.6 (`_extract_dates_and_deadline` now populates `start_at`/`end_at` for event dates and `deadline_at` only on explicit deadline cues; `REAL-02`, `REAL-06`, `REAL-07`, `REAL-11` now report `deadline_at=None`).
2. **Attachments (`REAL-08`):** Seating plans/schedules inside `.xlsx`/`.pdf` attachments are not parsed in the MVP.
3. **Migration `0002_subcategory`:** Tested in isolation (`upgrade` + `downgrade`); awaiting approval before running `alembic upgrade head` on the live local PostgreSQL DB. See [PHASE_3_6_QUALITY_HARDENING_REPORT.md](file:///Users/ajterminator45/Desktop/MOTION/docs/PHASE_3_6_QUALITY_HARDENING_REPORT.md) for the full data model gap analysis.
