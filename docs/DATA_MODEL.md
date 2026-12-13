# Data Model — MOTION

**Database:** PostgreSQL 16+ (timezone-aware `TIMESTAMPTZ` everywhere, managed via Alembic migrations)  

---

## 1. Core Relational Entities (14 Tables)

1. **`institutions`**: Tenant boundary (`id`, `name`, `slug`, `domain`, `timezone`, `settings_json`, `created_at`).
2. **`users`**: Authenticated accounts (`id`, `institution_id`, `email`, `display_name`, `role` [`student`|`moderator`|`admin`], `is_active`, `created_at`, `updated_at`).
3. **`user_profiles`**: Student attributes for eligibility & personalization (`id`, `user_id`, `branch`, `graduation_year`, `semester`, `interests_json`, `digest_enabled`, `updated_at`).
4. **`mail_connections`**: Authorized Outlook connection (`id`, `user_id`, `institution_id`, `provider` [`microsoft_graph`], `external_account_id`, `mailbox_email`, `status` [`connected`|`disconnected`|`error`], `encrypted_token_cache`, `last_error`, `connected_at`, `disconnected_at`).
5. **`sync_states`**: Incremental Graph delta cursors (`id`, `mail_connection_id`, `delta_link`, `last_synced_at`, `last_sync_status`, `messages_fetched_count`).
6. **`source_messages`**: Strictly owner-scoped raw/normalized email records (`id`, `institution_id`, `owner_user_id`, `mail_connection_id`, `external_message_id`, `internet_message_id`, `sender_email`, `sender_name`, `subject`, `received_at`, `raw_body_text`, `normalized_text`, `extracted_urls_json`, `content_fingerprint`, `retention_expires_at`, `created_at`).
   - *Uniqueness:* `(mail_connection_id, external_message_id)`.
7. **`extraction_runs`**: Provenance & cost tracking (`id`, `source_message_id`, `pipeline_version`, `provider`, `model_name`, `status`, `token_input_count`, `token_output_count`, `estimated_cost_usd`, `error_message`, `created_at`).
8. **`announcement_candidates`**: Extracted structured items awaiting validation/moderation (`id`, `institution_id`, `owner_user_id`, `source_message_id`, `extraction_run_id`, `title`, `description`, `organizer`, `category`, `registration_url`, `start_at`, `end_at`, `deadline_at`, `timing_raw_text`, `location`, `mode`, `eligibility_text`, `branches_json`, `years_json`, `semesters_json`, `tags_json`, `confidence`, `candidate_fingerprint`, `privacy_flags_json`, `review_status` [`pending`|`approved`|`rejected`|`private_only`], `created_at`).
9. **`announcements`**: Canonical product objects (`id`, `institution_id`, `owner_user_id` [nullable for institutional], `canonical_fingerprint`, `title`, `description`, `organizer`, `category`, `registration_url`, `start_at`, `end_at`, `deadline_at`, `timing_raw_text`, `location`, `mode`, `eligibility_text`, `branches_json`, `years_json`, `semesters_json`, `tags_json`, `visibility` [`PUBLIC`|`COHORT`|`PERSONAL`], `publication_status` [`draft`|`pending_review`|`published`|`archived`], `published_at`, `created_at`, `updated_at`).
   - *Uniqueness:* `(institution_id, canonical_fingerprint)`.
10. **`announcement_sources`**: Restricted provenance linking canonical announcements to one or more private `source_messages` (`id`, `announcement_id`, `source_message_id`, `candidate_id`, `created_at`).
    - *Uniqueness:* `(announcement_id, source_message_id)`.
11. **`bookmarks`**: Student saved announcements (`id`, `user_id`, `announcement_id`, `created_at`).
    - *Uniqueness:* `(user_id, announcement_id)`.
12. **`jobs`**: PostgreSQL-backed background queue (`id`, `job_type`, `payload_json`, `status` [`pending`|`running`|`completed`|`failed`|`dead`], `attempts`, `max_attempts`, `run_after`, `locked_at`, `locked_by`, `last_error`, `idempotency_key`, `created_at`, `updated_at`).
    - *Uniqueness:* `idempotency_key` (where non-null).
13. **`moderation_events`**: Approval/rejection history (`id`, `institution_id`, `announcement_id`, `candidate_id`, `actor_user_id`, `action`, `previous_status`, `new_status`, `reason`, `created_at`).
14. **`audit_logs`**: Security & administrative audit trail (`id`, `institution_id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `metadata_json`, `created_at`).

## 2. Key Invariants
- Student-facing APIs serialize `announcements` and never expose `source_messages` body/tokens or other users' identifiers.
- `visibility` (`PUBLIC` | `COHORT` | `PERSONAL`) and `publication_status` (`draft` | `pending_review` | `published` | `archived`) are separate columns.
- One `source_message` can produce multiple `announcement_candidates`; one `announcement` can reference multiple `source_messages` via `announcement_sources`.
