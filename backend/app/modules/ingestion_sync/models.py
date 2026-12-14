import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class SyncState(Base):
    __tablename__ = "sync_states"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    mail_connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("mail_connections.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    delta_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[str] = mapped_column(String(32), nullable=False, default="idle")
    messages_fetched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="manual_import")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    submitted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    filtered_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    candidates_created_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    file_results_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SourceMessage(Base):
    __tablename__ = "source_messages"
    __table_args__ = (
        CheckConstraint(
            "(mail_connection_id IS NOT NULL AND ingestion_source_type = 'microsoft_graph') "
            "OR (mail_connection_id IS NULL AND ingestion_source_type = 'manual_import')",
            name="ck_source_messages_provenance",
        ),
        Index(
            "uq_source_message_graph_external_id",
            "mail_connection_id",
            "external_message_id",
            unique=True,
            postgresql_where=text("mail_connection_id IS NOT NULL"),
        ),
        Index(
            "uq_source_message_manual_sha256",
            "institution_id",
            "source_file_sha256",
            unique=True,
            postgresql_where=text("source_file_sha256 IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mail_connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("mail_connections.id", ondelete="CASCADE"), nullable=True, index=True
    )
    ingestion_source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="microsoft_graph")
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_file_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    external_message_id: Mapped[str] = mapped_column(String(512), nullable=False)
    internet_message_id: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sender_email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    raw_body_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_urls_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    content_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    retention_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
