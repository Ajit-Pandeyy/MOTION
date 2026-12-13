# Phases 0–3 Integration & Validation Milestone

**Status:** Ready for Human-Led Live Integration Testing (Phase 4 is intentionally paused pending sign-off).  
**Important Note:** All Phase 2 and Phase 3 tests executed so far used **mocked** Microsoft Entra/Graph (`MockMsalAuthClient`, `MockMicrosoftGraphClient`) and **mocked/deterministic** extraction (`MockLLMAdapter`, `DeterministicFallbackExtractor`). Neither live Outlook/Graph nor a live external LLM provider has been verified yet.

---

## 1. Required Microsoft Entra ID & Graph Configuration
1. Sign in to **Microsoft Entra admin center** (`entra.microsoft.com`) → **Identity** → **Applications** → **App registrations** → **New registration**.
2. **Name:** `MOTION Local Dev` (or institutional pilot name).
3. **Supported account types:** Choose **Accounts in this organizational directory only** (Single tenant — recommended if your college tenant allows it) or **Multitenant**.
4. **Redirect URI (Web):** Exact URL from `backend/app/modules/authentication/router.py`:
   ```
   http://localhost:8000/api/v1/auth/microsoft/callback
   ```
5. **Certificates & secrets:** Create a **New client secret** and copy its **Value** immediately.
6. **API permissions:** Add **Microsoft Graph → Delegated permissions → `Mail.Read`** ONLY.
   - **Do NOT** add `Mail.Send`, `Mail.ReadWrite`, or Application permissions.
   - If your college IT tenant blocks unverified user consent for `Mail.Read`, note this as a tenant-policy blocker (do not bypass).

---

## 2. Required LLM Provider Configuration (Optional for Live Extraction)
MOTION supports running at zero LLM cost using `DeterministicFallbackExtractor` (`LLM_PROVIDER=none`) or simulated extraction (`LLM_PROVIDER=mock`). `HttpLLMAdapter` (`backend/app/modules/classification_extraction/llm_adapter.py`) is now wired into `get_llm_adapter()` and supports:
- `openai` (OpenAI Chat Completions JSON mode)
- `openai_compatible` (any OpenAI-compatible endpoint via `LLM_BASE_URL`)
- `gemini` (Google Gemini `generateContent` JSON mode)

On any HTTP timeout, transient `429`/`5xx` error (after bounded retries), or malformed JSON/Pydantic validation failure, `HttpLLMAdapter` automatically falls back to `DeterministicFallbackExtractor`.

---

## 3. Exact `.env` Variables & Setup Instructions
Copy `.env.example` to `.env` (already gitignored) and configure:

| Variable | Public / Secret | Example / Action |
|---|---|---|
| `SECRET_KEY` | Secret | `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `CSRF_SECRET` | Secret | `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `TOKEN_ENCRYPTION_KEY` | Secret | `python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `DATABASE_URL` | Secret (local dev) | `postgresql+psycopg://motion:motion_dev_password@localhost:5432/motion` |
| `MICROSOFT_CLIENT_ID` | Public | Application (client) ID from Entra |
| `MICROSOFT_CLIENT_SECRET` | Secret | Client secret Value from Entra |
| `MICROSOFT_TENANT_ID` | Public | Directory (tenant) ID (or `common`) |
| `MICROSOFT_REDIRECT_URI` | Public | `http://localhost:8000/api/v1/auth/microsoft/callback` |
| `MICROSOFT_USE_MOCK` | Public | Set to `false` for live Outlook testing |
| `LLM_PROVIDER` | Public | `none`, `mock`, `openai`, `openai_compatible`, or `gemini` |
| `LLM_MODEL` | Public | e.g., `gpt-4o-mini` or `gemini-2.5-flash` |
| `LLM_API_KEY` | Secret | Leave empty for deterministic fallback |
| `LLM_BASE_URL` | Public | Optional custom base URL (for `openai_compatible`) |
| `LLM_TIMEOUT_SECONDS` | Public | `20.0` |
| `LLM_MAX_RETRIES` | Public | `2` |

---

## 4. Controlled Testing Procedure (Actual Outlook Mailbox)
1. Start PostgreSQL (`docker compose up -d postgres`) and verify `cd backend && .venv/bin/alembic current` is at `0001_initial (head)`.
2. Start backend: `cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`.
3. Call `GET http://127.0.0.1:8000/api/v1/auth/microsoft/login?redirect=true` in a browser and sign in with your consenting college Outlook account.
4. Confirm redirect to `/settings?connected=1` and check `GET http://127.0.0.1:8000/api/v1/auth/me` returns `has_connected_mailbox: true`.
5. Copy your `motion_csrf` cookie value and trigger bounded initial sync:
   ```bash
   curl -i -b cookies.txt -H "X-CSRF-Token: <CSRF>" -X POST http://127.0.0.1:8000/api/v1/mail-connections/<CONNECTION_ID>/sync
   ```
6. Run the sync command a **second** time immediately and verify `sync_mode: "delta"`, `messages_created: 0`.
7. Run the intelligence pipeline worker on ingested `source_messages` and inspect `extraction_runs`, `announcement_candidates`, and `announcements`.
8. Test `POST /api/v1/mail-connections/<CONNECTION_ID>/disconnect` and verify `mail_connections.encrypted_token_cache` is `NULL`.

---

## 5. Representative Test Cases (Evaluation Matrix)

| Area | Test Case | Expected Behavior |
|---|---|---|
| **Classification** | Hackathon, internship, workshop, academic, personal notice | Correct `category` assigned; personal notices flagged `personal_notice_detected` |
| **Extraction** | Single email containing 2 distinct opportunities | Produces 2 `AnnouncementCandidate`s; missing fields remain `null` (never invented) |
| **Deduplication** | Forwarded/repeated email with identical normalized content | `status: "duplicate_skipped"`, `llm_invoked: false`, 0 duplicate announcements |
| **Privacy** | Email containing personal email/phone/roll number | `redact_pii` masks identifiers before LLM; `visibility` stays `PERSONAL` |
| **Failure Handling** | Missing CSRF header, expired/invalid OAuth state, Graph 410/429 | Clean 403/400/410/502 JSON error via `MotionError`; job retries with exponential backoff |

---

## 6. API Usage & Cost Tracking
- Every pipeline extraction records an `extraction_runs` row with `provider`, `model_name`, `token_input_count`, `token_output_count`, and `estimated_cost_usd`.
- Track:
  - **LLM Skip Rate:** `%` of ingested emails filtered out or deduplicated before any LLM call.
  - **Cost per Unique Announcement:** `SUM(estimated_cost_usd) / COUNT(DISTINCT announcements.id)`.

---

## 7. Verification & Sign-Off Checklist (Complete Before Phase 4)
- [ ] Live Entra ID sign-in succeeds with delegated `Mail.Read` only.
- [ ] Initial sync + repeat delta sync verified against real Outlook inbox (0 duplicates).
- [ ] Representative real college emails evaluated for precision, extraction accuracy, and PII redaction.
- [ ] Disconnect workflow verified (token cache wiped).
- [ ] Bugs, limitations, or tenant consent issues documented below:
  - *Verified Locally (Pre-Live):* PostgreSQL `FOR UPDATE SKIP LOCKED` concurrent worker claiming and exponential backoff retries verified against local PostgreSQL (`test_postgres_skip_locked_concurrent_workers_and_retries`); `HttpLLMAdapter` verified via `httpx.MockTransport` (`test_http_llm_adapter_*`).
  - *Still Unverified (Requires Live Credentials):* Live Microsoft Entra ID OAuth consent in your college tenant, live Graph `/me/mailFolders/inbox/messages/delta` pagination/410 handling, and live LLM extraction quality/latency against real college emails.
