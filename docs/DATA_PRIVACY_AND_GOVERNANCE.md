# MOTION — Institutional Data Privacy & Governance

**Scope:** ABES Engineering College Controlled Pilot  
**Intelligence Mode:** `LLM_PROVIDER=none` (Deterministic local extraction only; zero external AI API calls)

---

## 1. Data Inventory: Processed vs. Stored vs. Exposed

| Data Category | Source & Storage Location | Who Can Access | Exposed in Student Feed? |
|---|---|---|---|
| **Raw Institutional Emails** | Uploaded `.msg`/`.eml` or future admin Graph sync → `source_messages` (`raw_body_text`, `sender_email`, `subject`) | Owner admin & backend worker only (owner- + institution-scoped) | **Never.** Canonical announcements are separate database entities. |
| **Canonical Announcements** | Extracted, validated, and human-moderated → `announcements` + `announcement_sources` | Approved `@abes.ac.in` users matching `visibility` (`PUBLIC` or `COHORT`) | **Yes** (approved `PUBLIC` / eligible `COHORT` only). |
| **Extracted Posters & Images** | Extracted from `.msg`/`.eml`, EXIF-stripped & re-encoded via Pillow → `media_assets` (`backend/media_storage/`) | Authenticated users via `GET /api/v1/media/{id}` after explicit admin approval | **Only approved `AnnouncementMedia`** for visible announcements. |
| **Student Account & Credentials** | Student registration → `users` (`email`, `display_name`, Argon2id `password_hash`, `role`, `account_status`, `session_version`) | Authenticated user (self) and admins (lifecycle management; never password hashes) | **Never.** |
| **Student Academic Profile & Bookmarks** | Student-configured → `user_profiles` (`branch`, `academic_year`, `semester`, `graduation_year`, `skills`, `career_goals`, `cohort_verified`) & `bookmarks` | Owner student only (admins may set `cohort_verified`) | **Never.** |
| **Administrative Audit Trail** | Security, approval, moderation, import, and recovery actions → `audit_logs` & `moderation_events` | Admins (`admin` role) | **Never.** |

---

## 2. Privacy & Access-Control Boundaries

1. **Zero Anonymous Institutional Feed Access:** All institutional announcement, recommendation, bookmark, profile, and media endpoints require an authenticated, `approved` account. The public landing page displays strictly synthetic preview data.
2. **Strict `PERSONAL` Isolation:** Any candidate flagged as `PERSONAL` (e.g., personal student marks, individual fee notices, disciplinary/personal correspondence) is blocked by backend policy from being published as `PUBLIC` or `COHORT`, and `PERSONAL` items are never returned in shared feeds or recommendations.
3. **Human-Controlled Publication:** Automated extraction only creates `AnnouncementCandidate` records (`pending_review`). No announcement or poster becomes visible to students until an authorized `moderator` or `admin` explicitly reviews and publishes it.
4. **Institution-Scoped Queries:** Every database query for `announcements`, `source_messages`, `media_assets`, `users`, and `audit_logs` filters by `institution_id`.
5. **`cohort_verified` Eligibility Boundary:** Student-editable `branch`, `semester`, and `graduation_year` personalize recommendations, but `COHORT`-restricted announcements require `user_profiles.cohort_verified = True` (set by an administrator). Editing academic fields automatically invalidates `cohort_verified` until re-verified.
6. **Zero External LLM Transmission (`LLM_PROVIDER=none`):** In the current pilot configuration, MOTION performs all normalization, filtering, PII redaction, classification, date/URL extraction, and deduplication locally in Python. No email text, student names, or institutional communications leave the server for third-party AI APIs.

---

## 3. Authentication, Session & Media Security

- **Password Hashing:** Argon2id (`argon2-cffi`) with per-user salts; minimum password length enforced.
- **Session & CSRF Protection:** HTTP-only, `SameSite=Lax` `motion_session` cookies (`Secure=true` enforced in production via `SESSION_COOKIE_SECURE=true`) carrying signed tokens with `session_version`, validated against PostgreSQL on every request. State-changing endpoints enforce double-submit CSRF (`X-CSRF-Token`).
- **Account Lifecycle & Recovery:**
  - Registration (`@abes.ac.in` only) creates `pending_approval` accounts; login is blocked until admin approval.
  - Suspension or rejection immediately blocks access and increments `session_version` to revoke active sessions.
  - Password recovery uses admin-generated, single-use, time-limited reset tokens (`password_reset_tokens`) stored hashed in PostgreSQL—requiring no outbound SMTP dependency for the pilot.
- **Protected Media Storage:** Uploaded/extracted images are validated by magic bytes + Pillow (dimension/pixel-bomb limits), EXIF metadata is stripped, files are stored outside static web roots (`MEDIA_STORAGE_DIR`), and `/api/v1/media/{id}` enforces per-asset announcement visibility and approval checks.

---

## 4. Retention, Deletion & Backup Governance

- **Raw Source Retention:** `source_messages.retention_expires_at` defaults to `SOURCE_RETENTION_DAYS=90` and is actively enforced by `RetentionService` (`POST /api/v1/admin/maintenance/retention-cleanup` and `python -m app.cli retention-cleanup [--execute]`, defaulting to dry-run). Expired raw email bodies (`raw_body_text`, `normalized_text`) are scrubbed while preserving canonical announcements, provenance, and approved `AnnouncementMedia` posters; unlinked expired source messages and unreferenced `MediaAsset` files are deleted.
- **Account Suspension vs. Deactivation vs. Permanent Deletion:**
  - **Suspension (`account_status="suspended"`):** Temporary administrative hold; revokes active sessions (`session_version += 1`) and blocks access while preserving data for review/reactivation.
  - **Deactivation (`POST /api/v1/profile/deactivate`, `is_active=False`):** Soft account disablement; revokes active sessions and blocks access while preserving history.
  - **Permanent Deletion (`DELETE /api/v1/profile/account` with password confirmation + CSRF):** Permanently deletes the `User`, `UserProfile`, `Bookmark`, `PasswordResetToken`, and `MailConnection` records and writes an anonymized `AuditLog` entry without PII. Canonical campus announcements remain intact.
- **Backup Protection:** PostgreSQL dumps (`pg_dump`) and `media_storage` archives contain institutional communications and student records. Backups must be stored encrypted with restricted admin-only access, excluded from Git (`*_backup.sql`, `*_backup.tar.gz`), and governed by an IT-approved retention window (e.g., 30 days).

---

## 5. Administrator Responsibilities & Unresolved IT Questions

### Administrator Responsibilities
- Import only authorized institutional announcement emails (never private personal correspondence).
- Verify student identity before approving `pending_approval` accounts.
- Review extracted fields, deadlines, visibility (`PUBLIC`/`COHORT`), and posters before publishing.
- Rotate `SECRET_KEY`, `CSRF_SECRET`, and `TOKEN_ENCRYPTION_KEY` securely if compromised.

### Unresolved Decisions Requiring College IT Sign-Off Before Pilot
1. Final retention period for raw `source_messages` (`90` days proposed) and backups (`30` days proposed).
2. Designated institutional data controller / faculty oversight contact for incident escalation.
3. Hosting location (college server vs. approved cloud VM) and backup encryption/storage location.
4. Whether future phases will enable Microsoft Entra SSO for students or external LLM APIs (both remain disabled in the pilot).
