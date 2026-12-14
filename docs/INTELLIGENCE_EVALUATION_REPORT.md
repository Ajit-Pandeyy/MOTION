# MOTION — Intelligence Evaluation Report

**Date:** 2026-12-13  
**Evaluator:** Deterministic Baseline (`DeterministicFallbackExtractor` + `FilterPolicy` + `normalize_email` + `redact_pii`)  
**Dataset:** 27 total emails (**11 real** `.msg` college emails + **16 synthetic** evaluation cases)  
**External Paid LLM Calls Made:** **0** (all real emails kept local and never transmitted externally)

---

## 1. Dataset Composition & Category Distribution

| Primary Category | Real (`11`) | Synthetic (`16`) | Total (`27`) |
|---|---|---|---|
| `student_achievements` | 2 (`REAL-03`, `REAL-04`) | 1 (`SYN-16`) | 3 |
| `hackathons_competitions` | 3 (`REAL-01`, `REAL-05`, `REAL-06`) | 1 (`SYN-13`) | 4 |
| `internships_placements` | 0 | 3 (`SYN-01`, `SYN-02`, `SYN-07`) | 3 |
| `career_opportunities` | 0 | 2 (`SYN-03`, `SYN-08`) | 2 |
| `workshops_events` | 4 (`REAL-02`, `REAL-07`, `REAL-10`, `REAL-11`) | 1 (`SYN-06` item 1) | 5 |
| `academic` | 1 (`REAL-08`) | 2 (`SYN-09`, `SYN-14`) | 3 |
| `notices_administration` | 1 (`REAL-09`) | 2 (`SYN-10`, `SYN-15`) | 3 |
| `miscellaneous` | 0 | 1 (`SYN-05`) | 1 |
| Filtered Out (Irrelevant) | 0 | 2 (`SYN-11`, `SYN-12`) | 2 |
| Multi-category (`SYN-06` item 2) | — | *(+1 `internships_placements`)* | *(+1)* |

---

## 2. Classification & Extraction Results

### Overall Accuracy (Post-Taxonomy Alignment)
- **Relevance Filtering:** **27 / 27 (100%)** — `SYN-11` (OTP) and `SYN-12` (newsletter) filtered out with zero LLM calls; all 25 relevant emails passed.
- **Primary Category Accuracy:**
  - **Synthetic (`14` relevant):** **14 / 14 (100%)** matched expected primary category.
  - **Real (`11`):** **9 / 11 (81.8%)** matched expected primary category (`REAL-02`, `REAL-03`, `REAL-04`, `REAL-05`, `REAL-07`, `REAL-08`, `REAL-09`, `REAL-10`, `REAL-11`).
- **Multi-Announcement Extraction:**
  - `SYN-06` (2-item digest): **2 / 2** extracted with distinct categories (`workshops_events`, `internships_placements`).
  - `REAL-07` (numbered objectives inside 1 event): **1 / 1** (fixed from initial baseline where it falsely split into 7 items).
  - `REAL-01` (13-hackathon digest): Split into **19** sections instead of 13 (over-splitting on intro/closing bullets).

### Field-Level Extraction Completeness & Accuracy
- **URL Extraction:** Extracted valid HTTP/HTTPS URLs cleanly and dropped broken scheme-less URLs (`SYN-13` `www.ideathon-broken-link` → `None`).
- **Deadlines:** ISO dates (`YYYY-MM-DD`, e.g., `SYN-01`, `SYN-03`, `SYN-04`, `SYN-06`, `SYN-13`) extracted accurately; **human-readable dates** (`28 December 2026` in `REAL-05`, `10th December, 2026` in `REAL-11`) were **not** parsed by the deterministic regex (`deadline_at=None`).
- **Eligibility & Mode:** Branch/semester extraction worked on structured text (`B.Tech`, `CSE`, `ECE`, `6th semester`); `REAL-08` seating plan details reside in an `.xlsx`/`.pdf` attachment (out of scope for MVP).
- **Missing Fields:** Never invented when absent (`REAL-06`, `SYN-02`, `SYN-05`).

---

## 3. Deduplication & Privacy Results
- **Exact Duplicate (`SYN-07` vs `SYN-01`):** Caught by `content_fingerprint` before extraction (`dup=True`, zero LLM calls).
- **Forwarded Email (`SYN-08` vs `SYN-03`):** `Fwd:` prefix and forwarding header altered `content_fingerprint`, so it was not caught as an exact content duplicate; candidate-level URL + normalized-title matching is needed to merge forwarded copies.
- **PII Redaction:**
  - University roll numbers (`2300321540120` in `REAL-03`, `2400321540160` in `REAL-04`, `BT22CSE042` in `SYN-10`), personal emails, and phone numbers were redacted before any LLM adapter call.
  - Fixed a baseline false positive where ISO dates (`2026-12-28` in `SYN-14`) triggered `pii_phone_redacted`.
- **Privacy & Visibility Enforcement:** All 25 processed emails remained `visibility="PERSONAL"` and `review_status="private_only"` under personal pilot policy.

---

## 4. Documented Failure Cases & Recommended Improvements

| ID | Observed Failure | Root Cause | Recommended Fix |
|---|---|---|---|
| `REAL-01` | Over-split into 19 fragments; sections fell back to `miscellaneous` | `SECTION_SPLIT_RE` splits intro/outro bullets with URLs; child sections don't inherit parent subject context (`hackathon`) | Use `HttpLLMAdapter` for multi-URL digests or inherit parent subject category when child section has no explicit category match |
| `REAL-06` | Classified as `workshops_events` instead of `hackathons_competitions` | `"workshop"`/`"hands-on"` check ran before `"hackathon"`/`"makeathon"` | Prioritize `hackathons_competitions` (and include `"makeathon"`) before generic `workshops_events` keywords |
| `REAL-05` | `deadline_at` was `None` for `"28 December 2026"` | `_extract_deadline()` only matches ISO `YYYY-MM-DD` | Add `DD Month YYYY` date parsing alongside ISO dates |
| `SYN-08` | Forwarded copy (`Fwd:`) not caught by exact `content_fingerprint` | Forwarding header (`---------- Forwarded message ---------`) changes body hash | Strip `Fwd:`/`Re:` prefixes and forwarding headers before computing `content_fingerprint`, or rely on candidate-level URL deduplication |
