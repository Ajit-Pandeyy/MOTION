# Security & Privacy Specification — MOTION

## 1. Core Data Classification
- **Sensitive / Owner-Scoped:** OAuth token caches, `source_messages` (`raw_body_text`, `sender_email`, `subject`), `user_profiles`, session identifiers.
- **Product / Controlled:** Canonical `announcements` (`PERSONAL` is owner-only; `COHORT` is branch/year/semester-gated; `PUBLIC` is institution-authenticated).

## 2. Authentication & Session Security
- **Independent Student Auth:** Students register with exact `@abes.ac.in` emails and MOTION-specific passwords hashed with Argon2id (`argon2-cffi`). Accounts start as `pending_approval` and require manual administrator approval before accessing institutional feeds.
- **Microsoft Entra ID + MSAL (Admin Ingestion Only):** Authorization-code flow is restricted to authenticated `admin` accounts (`require_roles("admin")`) for connecting institutional mailboxes with delegated `Mail.Read` only. Students never connect Outlook mailboxes.
- **No Frontend Tokens:** OAuth access/refresh tokens never enter browser `localStorage`, `sessionStorage`, or frontend JS bundles.
- **Session, Revocation & CSRF:** HTTP-only, `SameSite=Lax`, `Secure` (in HTTPS/prod) `motion_session` cookies embed `session_version`, validated against the database on every request and incremented on logout/suspension. CSRF protection (`GET /api/v1/auth/csrf` + `X-CSRF-Token`) is enforced on registration, login, logout, and state-changing API calls. Sliding-window rate limiting protects `/auth/register` and `/auth/login`.
- **Cohort Eligibility Boundary:** Student-editable profile fields (`branch`, `graduation_year`, `semester`) do not grant `COHORT` access unless `user_profiles.cohort_verified` is `True`.
- **Token Cache Encryption:** MSAL token caches stored in `mail_connections.encrypted_token_cache` encrypted at rest with Fernet/AES (`TOKEN_ENCRYPTION_KEY`).

## 3. Privacy Boundaries & LLM Guardrails
- **Owner-Scoped Queries:** Every `source_messages` and `mail_connections` query filters by `owner_user_id == current_user.id` and `institution_id == current_user.institution_id`.
- **PII Redaction:** Before eligible text is sent to an external LLM, deterministic rules redact personal email addresses, phone numbers, student roll numbers, and personal names where detected.
- **No AI Auto-Publication:** LLMs may only propose `category` and extracted fields. Backend policy and human moderators control `visibility` and `publication_status`.
- **Retention & Deletion:** `source_messages.retention_expires_at` defaults to `SOURCE_RETENTION_DAYS=90` and is enforced via `RetentionService` (`POST /api/v1/admin/maintenance/retention-cleanup` and `python -m app.cli retention-cleanup [--execute]`), scrubbing expired raw bodies while preserving canonical announcements/approved posters and deleting unreferenced media. Users can disconnect Outlook (wiping tokens), deactivate (`POST /api/v1/profile/deactivate`), or permanently delete their account (`DELETE /api/v1/profile/account`).

## 4. Secrets & Environment Management
- All secrets live in environment variables (`.env`, gitignored).
- `.env.example` contains placeholders only.
- Never log tokens, raw email bodies, or credentials.
