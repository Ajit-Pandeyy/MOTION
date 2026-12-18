# MOTION — Institutional IT Approval Requirements

**Prepared For:** ABES Engineering College IT & Information Security Review  
**Platform:** MOTION (Student Information Intelligence Platform)  
**Current Mode:** Independent Student Auth + Admin Manual `.msg`/`.eml` Ingestion (`LLM_PROVIDER=none`)

---

## 1. Executive Summary for College IT

MOTION separates **student authentication** from **institutional email ingestion**:

- **Students never grant Outlook/Microsoft Graph permissions.** Students register with `@abes.ac.in` and a MOTION-specific password (Argon2id), verified manually by an authorized administrator before gaining access.
- **Zero external AI transmission by default.** With `LLM_PROVIDER=none`, all filtering, classification, date/URL extraction, and deduplication run deterministically on MOTION's own backend—no institutional email content is sent to external LLM APIs.
- **Microsoft Graph is strictly administrator-only and read-only (`Mail.Read`).** Until IT approves a Microsoft Entra ID app registration, MOTION ingests announcements solely through administrator-uploaded `.msg`/`.eml` files.

---

## 2. Specific Approvals Requested from College IT

| # | Approval Item | Required for Pilot (Manual Import Mode)? | Required for Live Microsoft Graph Sync? | Notes / Risk Mitigation |
|---|---|---|---|---|
| **IT-1** | **Pilot Hosting & Domain/HTTPS Authorization** | **Yes** | Yes | Approve deployment host/VM or college subdomain with TLS/HTTPS (`SESSION_COOKIE_SECURE=true`). |
| **IT-2** | **Authorized Institutional Email Sources** | **Yes** | Yes | Confirm which official college announcement senders/mailboxes (e.g., `whatshappening@abes.ac.in`, TPO, academic notices) are approved for ingestion into MOTION. |
| **IT-3** | **Student Cohort Pilot Consent & Data Policy Sign-Off** | **Yes** | Yes | Approve `DATA_PRIVACY_AND_GOVERNANCE.md`, raw-email retention window (`SOURCE_RETENTION_DAYS=90`), and deletion procedures for 20–30 pilot students. |
| **IT-4** | **Microsoft Entra ID App Registration** | No (Deferred) | **Yes** | Register confidential client app in ABES Entra tenant; issue `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `MICROSOFT_TENANT_ID`. |
| **IT-5** | **Delegated `Mail.Read` Admin Consent** | No (Deferred) | **Yes** | Permit delegated `Mail.Read` (strictly read-only; no `Mail.Send`, `Mail.ReadWrite`, or application-wide `Mail.Read`) for the designated admin ingestion account only. |
| **IT-6** | **External LLM API Policy (Optional Future)** | No (`LLM_PROVIDER=none`) | No (`LLM_PROVIDER=none`) | Only required if MOTION later enables an external LLM provider; deterministic extraction handles current pilot without external APIs. |

---

## 3. Microsoft Graph Integration Readiness Audit

An independent audit of MOTION's existing MSAL and Microsoft Graph implementation (`backend/app/modules/authentication/msal_client.py`, `backend/app/modules/integrations/microsoft_graph/client.py`, `backend/app/modules/ingestion_sync/service.py`, `backend/app/modules/mail_connections/router.py`) confirms:

1. **Permission Scope:** `DELEGATED_SCOPES = ["Mail.Read"]` only. `Mail.Send` and `Mail.ReadWrite` are not requested or implemented.
2. **Admin-Only Access Control:** All Graph status, list, sync, and disconnect endpoints (`/api/v1/mail-connections/*`) enforce `Depends(require_roles("admin"))` plus CSRF (`require_csrf`) and owner/institution isolation (`user_id == current_user.id`, `institution_id == current_user.institution_id`).
3. **Entra Registration Parameters (When Approved):**
   - **Supported Account Types:** Single-tenant (`MICROSOFT_TENANT_ID=<abes-tenant-id>`) recommended for institutional pilot.
   - **Redirect URI (Web):** `https://<motion-domain>/api/v1/auth/microsoft/callback` (configured via `MICROSOFT_REDIRECT_URI`).
   - **Environment Variables:** `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `MICROSOFT_TENANT_ID`, `MICROSOFT_REDIRECT_URI`, `MICROSOFT_USE_MOCK=false`.
4. **Source & Folder Selection:** `HttpMicrosoftGraphClient.list_messages_delta` queries `GET https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages/delta` with `$select=id,internetMessageId,subject,from,receivedDateTime,bodyPreview,body` and `Prefer: outlook.body-content-type="text"`.
5. **Token Storage & Encryption:** Serialized MSAL token caches are encrypted at rest in `mail_connections.encrypted_token_cache` using Fernet AES-128-CBC + HMAC-SHA256 (`TOKEN_ENCRYPTION_KEY`), and decrypted only server-side during silent token acquisition. No tokens ever reach browser storage or frontend JS.
6. **Bounded Initial & Incremental Sync:** `IngestionService.sync_connection` enforces bounded initial sync (`max_pages=4`, `page_size=25`, `max_messages=100`), saves `sync_states.delta_link` for incremental delta syncs, handles `410` expired delta cursors cleanly, and deduplicates `SourceMessage` records by `(institution_id, external_message_id)`.
7. **Revocation & Disconnect:** `POST /api/v1/mail-connections/{connection_id}/disconnect` sets `status = "disconnected"`, wipes `encrypted_token_cache = None`, sets `disconnected_at`, and records a `microsoft_mailbox_disconnected` `AuditLog` entry.
8. **Verification Status:**
   - **Mocked-Verified:** MSAL state/CSRF validation, Fernet encryption/decryption, bounded/delta sync, owner isolation, and disconnect token wiping are verified in `tests/test_phase2_auth_and_ingestion.py`.
   - **Live Integration Status:** **Not yet verified** — awaiting college IT Entra ID registration and tenant consent. MOTION does not bypass tenant policies.
