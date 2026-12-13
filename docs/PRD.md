# Product Requirements Document (PRD) — MOTION

**Brand:** MOTION  
**Tagline:** Stay in the motion.  
**Target Audience:** College students (initially B.Tech students at a single institution)  

---

## 1. Problem Statement
College students receive critical opportunities and notices—hackathons, internships, open-source programs, workshops, academic deadlines, and administrative updates—through fragmented Outlook mailers. Important deadlines are buried in long threads, forwarded repeatedly across groups, and mixed with personal or irrelevant emails.

## 2. Product Thesis
MOTION is **not** a generic email summarizer or AI chatbot. It is an **information intelligence layer** between authorized college communication channels and students:
1. **Ingests** messages from authorized Outlook mailboxes via delegated `Mail.Read`.
2. **Filters & Deduplicates** deterministically before any LLM invocation.
3. **Extracts & Validates** structured announcement candidates (supporting multiple announcements per email).
4. **Enforces Privacy** by separating owner-scoped raw `source_messages` from canonical `announcements`.
5. **Presents** approved announcements in a calm, searchable, personalized feed.

## 3. Rollout Stages
1. **Stage 1 — Personal Pilot:** One consenting student connects their own college Outlook mailbox (`Mail.Read`). Extracted items remain `PERSONAL` (owner-only).
2. **Stage 2 — Multi-User:** Multiple students connect authorized mailboxes; equivalent announcements are deduplicated across sources; moderators review shared candidates.
3. **Stage 3 — Institution-Wide:** Approved central mailers contribute shared `PUBLIC` and `COHORT` announcements with institution governance.

## 4. Core Capabilities (MVP -> Full)
- **Authentication & Mail Connection:** Microsoft Entra ID + MSAL authorization-code flow (`Mail.Read` only), encrypted backend token cache, incremental Graph delta sync.
- **Intelligence Pipeline:** HTML normalization, data-driven sender/subject/keyword filtering, content/URL fingerprinting, selective LLM extraction with deterministic fallback, Pydantic validation, and PII redaction.
- **Visibility & Moderation:** `PUBLIC`, `COHORT`, and `PERSONAL` visibility levels; AI never authorizes publication.
- **Student Experience:** Dashboard (upcoming deadlines, relevant items, category shortcuts, saved items, sync status), full announcement list with search/filters, detail view, bookmarks, profile/eligibility preferences, and Outlook sync/disconnect/deletion controls.

## 5. Non-Goals (Deferred Until Evidenced Need)
- Microservices, Kubernetes, Redis/Celery, Kafka, or vector databases.
- Attachment/PDF parsing in the initial MVP.
- Autonomous AI chat interfaces or unmoderated auto-publishing to shared feeds.
- Requesting `Mail.Send` or `Mail.ReadWrite`.
