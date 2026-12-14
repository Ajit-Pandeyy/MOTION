# System Architecture — MOTION

**Style:** Modular Monolith + Separate PostgreSQL-Backed Worker Process  
**Stack:** React + TypeScript + Vite + Tailwind CSS | Python + FastAPI + SQLAlchemy 2.x + Alembic | PostgreSQL  

---

## 1. Architectural Principles
1. **Modular Monolith:** Clear internal package boundaries under `backend/app/modules/` without distributed-systems overhead.
2. **Source vs. Product Separation:** Raw `source_messages` are strictly owner-scoped and never exposed directly in shared student feeds. Canonical `announcements` are the product objects.
3. **Policy-Controlled Visibility:** `PUBLIC`, `COHORT`, and `PERSONAL` visibility + `publication_status` are enforced in backend queries and services. The LLM only classifies and extracts.
4. **Cost-Aware Pipeline:** Trusted-sender allowlist, subject/keyword rules, HTML normalization, and fingerprint/URL deduplication run *before* any LLM call.
5. **Idempotency:** Repeated syncs, retries, and job re-runs use unique constraints and deterministic keys to avoid duplicate records.

## 2. Backend Module Boundaries (`backend/app/modules/`)
- `authentication` — Independent student email/password registration & login (Argon2id), session cookies with `session_version` revocation, CSRF protection, and admin-only Entra ID mailbox binding.
- `users_institutions` — Institutions, users, and student `user_profiles` (branch, year, semester, interests).
- `mail_connections` — OAuth connection lifecycle, encrypted token cache references, disconnect/delete.
- `integrations.microsoft_graph` — Isolated HTTPX/MSAL Graph client (with mockable interface for tests/offline dev).
- `ingestion_sync` — Bounded initial sync, Graph delta cursor (`sync_states`), persisting `source_messages`.
- `email_normalization` — HTML cleaning, whitespace normalization, URL extraction.
- `sender_filtering` — Data-driven sender allowlists, subject rules, keyword rules.
- `deduplication` — Content fingerprints, canonical URLs, normalized title matching.
- `classification_extraction` — Multi-announcement extraction, provider-independent LLM adapter, deterministic fallback.
- `validation_privacy` — Link/date validation, institution timezone normalization, PII redaction, privacy rules.
- `announcements_moderation` — Canonical announcements, provenance (`announcement_sources`), `moderation_events`, visibility queries.
- `bookmarks_personalization` — Saved announcements, rule-based relevance ranking, deadline prioritization.
- `background_jobs` — PostgreSQL `jobs` table, `SELECT ... FOR UPDATE SKIP LOCKED` worker, retries with exponential backoff, structured logging.

## 3. Request & Background Processing Flow
```
Microsoft Graph (Delegated Mail.Read)
   │
   ▼
[Ingestion Service] ──► source_messages (owner-scoped) + sync_states (delta cursor)
   │
   ▼ (enqueues job in PostgreSQL `jobs` table)
[Worker Process]
   ├─► Normalization & Sender/Keyword Filtering (no LLM)
   ├─► Fingerprint & URL Deduplication (no LLM)
   ├─► Selective LLM / Deterministic Extraction ──► extraction_runs + announcement_candidates
   └─► Validation & Privacy Policy ──► PERSONAL candidate or Moderation Queue
   │
   ▼
[FastAPI REST API] ──► React Frontend (Dashboard, Feed, Details, Bookmarks, Settings)
```

## 4. Microsoft Graph Feasibility & External Setup Dependency
- **Required Permission:** Delegated `Mail.Read` only (never `Mail.Send` or `Mail.ReadWrite`).
- **Feasibility Note:** A student's delegated `Mail.Read` grants access only to *their own* mailbox, not central mailer mailboxes or other students' inboxes. Furthermore, some college Microsoft 365 tenants restrict unverified third-party app consent.
- **Mitigation:** All Graph interactions live behind `integrations.microsoft_graph` with a deterministic mocked client for development and automated tests. Live Microsoft Graph testing will be documented honestly once Entra app credentials and tenant consent are verified.
