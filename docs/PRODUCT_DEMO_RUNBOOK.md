# MOTION — Institutional Product Demonstration Runbook (5–10 Minutes)

**Audience:** College IT Representatives, Faculty Mentors, Pilot Stakeholders  
**Mode:** Offline-capable local demonstration (`LLM_PROVIDER=none`, `MICROSOFT_USE_MOCK=true`, no live Entra ID or external LLM required)  
**Privacy Rule:** Use **only** synthetic demonstration fixtures (e.g., `SDP/sample_emails/synthetic_cases/` or synthetic `.eml` files). Never use real student PII, real private `.msg` emails, production secrets, or live Outlook screenshots.

---

## Pre-Demo Checklist (2 Minutes Before Demo)
1. Confirm PostgreSQL 16 is running and migrated:
   ```bash
   docker compose up -d postgres
   cd backend && .venv/bin/alembic upgrade head
   ```
2. Provision a demo administrator (once):
   ```bash
   cd backend && .venv/bin/python -m app.cli create-admin
   ```
3. Start the three local services in separate terminals:
   - **Backend API:** `cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`
   - **Background Worker:** `cd backend && .venv/bin/python -m app.modules.background_jobs.worker`
   - **Frontend UI:** `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`
4. Verify `/api/v1/health/ready` returns `{"status":"ready","database":"connected"}`.
5. Have 1–2 synthetic `.eml` files ready (e.g., a synthetic hackathon announcement with an attached poster or `SDP/sample_emails/synthetic_cases/`).

---

## 10-Step Walkthrough (5–10 Minutes)

### Step 1 — Public Landing Page (`http://127.0.0.1:5173/`)
- Show the MOTION brand identity (`Stay in the motion.`), hero product showcase, category discovery overview, and interactive theme toggle (Light/Dark).
- Point out that the landing page uses **synthetic preview data only**—no real college emails or student data are exposed publicly.

### Step 2 — Student Registration & Pending Approval (`/register` → `/pending-approval`)
- Register a synthetic demo student (e.g., `demo.student@abes.ac.in`, full name `Demo Student`, password `DemoPassword!2026`).
- Show domain validation (`@abes.ac.in` required) and explain that registration immediately places the account in `pending_approval`.
- Confirm the student sees the **Pending Approval** screen and cannot access `/dashboard` or institutional feeds yet.

### Step 3 — Administrator Approval (`/login` → `/admin/approvals`)
- Sign in in an incognito/second browser window as the demo administrator.
- Navigate to **Admin Console → Approval Queue** (`/admin/approvals`), review `demo.student@abes.ac.in`, and click **Approve**.
- Show that the approval action is recorded in **Audit Logs** (`/admin/audit-logs`).

### Step 4 — Student Dashboard & Interest Configuration (`/dashboard` → `/interests`)
- Return to the student window, click **Check Status** (or sign in) to enter `/dashboard` (`Overview`).
- Visit **My Profile** (`/profile`) and **My Interests** (`/interests`) to set branch (`CSE`), semester (`6`), skills (`Python, Machine Learning`), and preferred categories (`Hackathons & Competitions`, `Internships & Placements`).

### Step 5 — Administrative Email Import (`/admin/sources`)
- In the admin window, navigate to **Sources** (`/admin/sources`).
- Note the clear status indicator for Microsoft Graph (admin-only, unconfigured/pending IT approval) and upload a synthetic `.eml` announcement via **Manual Email Import**.

### Step 6 — Background Intelligence Processing
- Explain that FastAPI creates a `SourceMessage` + `ImportBatch`, extracts valid images via `MediaService` (EXIF-stripped), and enqueues a `process_source_message` job.
- Show the worker terminal (or refresh `/admin/sources`) completing normalization, filtering, PII redaction, deterministic classification, and deduplication with `LLM_PROVIDER=none`.

### Step 7 — Candidate Review & Poster Selection (`/admin/moderation`)
- Open **Moderation Queue** (`/admin/moderation`) and click **Review & Moderate** on the extracted candidate.
- Show the extracted title, primary category, subcategory, dates/deadline, registration link, and **Extracted Media** picker (selecting a poster and setting it as **Primary poster**).

### Step 8 — Announcement Publication
- Confirm visibility (`PUBLIC` or `COHORT`) and click **Publish**.
- Point out that `PERSONAL` notices are blocked by backend policy from `PUBLIC`/`COHORT` publication.

### Step 9 — Personalized Student Feed (`/dashboard` & `/announcements`)
- Switch back to the student window and refresh **Overview** (`/dashboard`).
- Show the newly published announcement appearing in **Picked for You** / **Your Next Moves** with deterministic match reasons, and browse **All Updates** (`/announcements`) using `For Me`, `All Campus`, and `Upcoming Only` tabs.

### Step 10 — Bookmarking & Deadline Discovery (`/saved`)
- Open the announcement detail modal to inspect the protected poster (`/api/v1/media/{id}`) and registration link.
- Bookmark the announcement, show it persisted under **Saved** (`/saved`) and in the right contextual panel's **Recently Saved** / **Upcoming Deadlines** sections.

---

## Post-Demo Cleanup (Optional)
Delete the synthetic `demo.student@abes.ac.in` test account or reset the demo database if needed before the next presentation.
