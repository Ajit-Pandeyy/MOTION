"""initial_schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "institutions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False, unique=True),
        sa.Column("domain", sa.String(length=255), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("settings_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_institutions_slug", "institutions", ["slug"], unique=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False, unique=True),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_institution_id", "users", ["institution_id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "user_profiles",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("branch", sa.String(length=100), nullable=True),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("semester", sa.Integer(), nullable=True),
        sa.Column("interests_json", sa.JSON(), nullable=False),
        sa.Column("digest_enabled", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "mail_connections",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("external_account_id", sa.String(length=255), nullable=True),
        sa.Column("mailbox_email", sa.String(length=320), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("encrypted_token_cache", sa.Text(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("disconnected_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "provider", "mailbox_email", name="uq_mail_connection_owner_mailbox"),
    )
    op.create_index("ix_mail_connections_user_id", "mail_connections", ["user_id"])
    op.create_index("ix_mail_connections_institution_id", "mail_connections", ["institution_id"])

    op.create_table(
        "sync_states",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("mail_connection_id", sa.Uuid(), sa.ForeignKey("mail_connections.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("delta_link", sa.Text(), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(length=32), nullable=False),
        sa.Column("messages_fetched_count", sa.Integer(), nullable=False),
    )

    op.create_table(
        "source_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mail_connection_id", sa.Uuid(), sa.ForeignKey("mail_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_message_id", sa.String(length=512), nullable=False),
        sa.Column("internet_message_id", sa.String(length=512), nullable=True),
        sa.Column("sender_email", sa.String(length=320), nullable=False),
        sa.Column("sender_name", sa.String(length=255), nullable=True),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw_body_text", sa.Text(), nullable=True),
        sa.Column("normalized_text", sa.Text(), nullable=True),
        sa.Column("extracted_urls_json", sa.JSON(), nullable=False),
        sa.Column("content_fingerprint", sa.String(length=128), nullable=True),
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("mail_connection_id", "external_message_id", name="uq_source_message_connection_external_id"),
    )
    op.create_index("ix_source_messages_institution_id", "source_messages", ["institution_id"])
    op.create_index("ix_source_messages_owner_user_id", "source_messages", ["owner_user_id"])
    op.create_index("ix_source_messages_mail_connection_id", "source_messages", ["mail_connection_id"])
    op.create_index("ix_source_messages_sender_email", "source_messages", ["sender_email"])
    op.create_index("ix_source_messages_received_at", "source_messages", ["received_at"])
    op.create_index("ix_source_messages_content_fingerprint", "source_messages", ["content_fingerprint"])

    op.create_table(
        "extraction_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_message_id", sa.Uuid(), sa.ForeignKey("source_messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pipeline_version", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("token_input_count", sa.Integer(), nullable=False),
        sa.Column("token_output_count", sa.Integer(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_extraction_runs_source_message_id", "extraction_runs", ["source_message_id"])

    op.create_table(
        "announcement_candidates",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_message_id", sa.Uuid(), sa.ForeignKey("source_messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_run_id", sa.Uuid(), sa.ForeignKey("extraction_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("organizer", sa.String(length=200), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("registration_url", sa.String(length=1000), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timing_raw_text", sa.String(length=500), nullable=True),
        sa.Column("location", sa.String(length=300), nullable=True),
        sa.Column("mode", sa.String(length=32), nullable=True),
        sa.Column("eligibility_text", sa.Text(), nullable=True),
        sa.Column("branches_json", sa.JSON(), nullable=False),
        sa.Column("years_json", sa.JSON(), nullable=False),
        sa.Column("semesters_json", sa.JSON(), nullable=False),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("candidate_fingerprint", sa.String(length=128), nullable=False),
        sa.Column("privacy_flags_json", sa.JSON(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_announcement_candidates_institution_id", "announcement_candidates", ["institution_id"])
    op.create_index("ix_announcement_candidates_owner_user_id", "announcement_candidates", ["owner_user_id"])
    op.create_index("ix_announcement_candidates_source_message_id", "announcement_candidates", ["source_message_id"])
    op.create_index("ix_announcement_candidates_extraction_run_id", "announcement_candidates", ["extraction_run_id"])
    op.create_index("ix_announcement_candidates_candidate_fingerprint", "announcement_candidates", ["candidate_fingerprint"])

    op.create_table(
        "announcements",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("canonical_fingerprint", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("organizer", sa.String(length=200), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("registration_url", sa.String(length=1000), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timing_raw_text", sa.String(length=500), nullable=True),
        sa.Column("location", sa.String(length=300), nullable=True),
        sa.Column("mode", sa.String(length=32), nullable=True),
        sa.Column("eligibility_text", sa.Text(), nullable=True),
        sa.Column("branches_json", sa.JSON(), nullable=False),
        sa.Column("years_json", sa.JSON(), nullable=False),
        sa.Column("semesters_json", sa.JSON(), nullable=False),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("visibility", sa.String(length=32), nullable=False),
        sa.Column("publication_status", sa.String(length=32), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "canonical_fingerprint", name="uq_announcement_institution_fingerprint"),
    )
    op.create_index("ix_announcements_institution_id", "announcements", ["institution_id"])
    op.create_index("ix_announcements_owner_user_id", "announcements", ["owner_user_id"])
    op.create_index("ix_announcements_category", "announcements", ["category"])
    op.create_index("ix_announcements_deadline_at", "announcements", ["deadline_at"])
    op.create_index("ix_announcements_visibility", "announcements", ["visibility"])
    op.create_index("ix_announcements_publication_status", "announcements", ["publication_status"])

    op.create_table(
        "announcement_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("announcement_id", sa.Uuid(), sa.ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_message_id", sa.Uuid(), sa.ForeignKey("source_messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), sa.ForeignKey("announcement_candidates.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("announcement_id", "source_message_id", name="uq_announcement_source_pair"),
    )
    op.create_index("ix_announcement_sources_announcement_id", "announcement_sources", ["announcement_id"])
    op.create_index("ix_announcement_sources_source_message_id", "announcement_sources", ["source_message_id"])

    op.create_table(
        "bookmarks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("announcement_id", sa.Uuid(), sa.ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "announcement_id", name="uq_bookmark_user_announcement"),
    )
    op.create_index("ix_bookmarks_user_id", "bookmarks", ["user_id"])
    op.create_index("ix_bookmarks_announcement_id", "bookmarks", ["announcement_id"])

    op.create_table(
        "jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("job_type", sa.String(length=100), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.String(length=128), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=255), nullable=True, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_jobs_job_type", "jobs", ["job_type"])
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_run_after", "jobs", ["run_after"])

    op.create_table(
        "moderation_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("announcement_id", sa.Uuid(), sa.ForeignKey("announcements.id", ondelete="CASCADE"), nullable=True),
        sa.Column("candidate_id", sa.Uuid(), sa.ForeignKey("announcement_candidates.id", ondelete="CASCADE"), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_moderation_events_institution_id", "moderation_events", ["institution_id"])
    op.create_index("ix_moderation_events_announcement_id", "moderation_events", ["announcement_id"])
    op.create_index("ix_moderation_events_candidate_id", "moderation_events", ["candidate_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), sa.ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_institution_id", "audit_logs", ["institution_id"])
    op.create_index("ix_audit_logs_actor_user_id", "audit_logs", ["actor_user_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("moderation_events")
    op.drop_table("jobs")
    op.drop_table("bookmarks")
    op.drop_table("announcement_sources")
    op.drop_table("announcements")
    op.drop_table("announcement_candidates")
    op.drop_table("extraction_runs")
    op.drop_table("source_messages")
    op.drop_table("sync_states")
    op.drop_table("mail_connections")
    op.drop_table("user_profiles")
    op.drop_table("users")
    op.drop_table("institutions")
