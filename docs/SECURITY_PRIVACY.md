# Security & Privacy Specification — MOTION

## 1. Core Data Classification
- **Sensitive / Owner-Scoped:** OAuth token caches, `source_messages` (`raw_body_text`, `sender_email`, `subject`), `user_profiles`, session identifiers.
- **Product / Controlled:** Canonical `announcements` (`PERSONAL` is owner-only; `COHORT` is branch/year/semester-gated; `PUBLIC` is institution-authenticated).

## 2. Authentication & Session Security
- **Microsoft Entra ID + MSAL:** Authorization-code flow on the backend.
- **Minimal Scope:** Request **only** delegated `Mail.Read` (+ `User.Read` / `openid` / `profile` for identity). Never request `Mail.Send` or `Mail.ReadWrite`.
- **No Frontend Tokens:** OAuth access/refresh tokens never enter browser `localStorage`, `sessionStorage`, or frontend JS bundles.
- **Session & CSRF:** HTTP-only, `SameSite=Lax` (or `Strict`), `Secure` (in HTTPS/prod) session cookies + CSRF token verification on state-changing requests.
- **Token Cache Encryption:** MSAL token caches stored in `mail_connections.encrypted_token_cache` encrypted at rest with Fernet/AES (`TOKEN_ENCRYPTION_KEY`).

## 3. Privacy Boundaries & LLM Guardrails
- **Owner-Scoped Queries:** Every `source_messages` and `mail_connections` query filters by `owner_user_id == current_user.id` and `institution_id == current_user.institution_id`.
- **PII Redaction:** Before eligible text is sent to an external LLM, deterministic rules redact personal email addresses, phone numbers, student roll numbers, and personal names where detected.
- **No AI Auto-Publication:** LLMs may only propose `category` and extracted fields. Backend policy and human moderators control `visibility` and `publication_status`.
- **Retention & Deletion:** `source_messages.retention_expires_at` enforces configurable raw-email retention. Users can disconnect Outlook (wiping tokens) or delete their account/personal data cleanly.

## 4. Secrets & Environment Management
- All secrets live in environment variables (`.env`, gitignored).
- `.env.example` contains placeholders only.
- Never log tokens, raw email bodies, or credentials.
