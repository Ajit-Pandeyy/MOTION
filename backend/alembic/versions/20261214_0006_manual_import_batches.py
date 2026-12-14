"""manual_import_batches

Revision ID: 0006_manual_import_batches
Revises: 0005_password_reset_tokens
Create Date: 2026-12-14
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_manual_import_batches"
down_revision: Union[str, None] = "0005_password_reset_tokens"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "import_batches",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="manual_import"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("submitted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("filtered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("candidates_created_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("file_results_json", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_import_batches_institution_id", "import_batches", ["institution_id"])

    op.alter_column("source_messages", "mail_connection_id", existing_type=sa.Uuid(), nullable=True)
    op.add_column(
        "source_messages",
        sa.Column("ingestion_source_type", sa.String(length=32), nullable=False, server_default="microsoft_graph"),
    )
    op.add_column("source_messages", sa.Column("import_batch_id", sa.Uuid(), nullable=True))
    op.add_column("source_messages", sa.Column("source_file_sha256", sa.String(length=64), nullable=True))
    op.add_column("source_messages", sa.Column("original_filename", sa.String(length=255), nullable=True))

    op.create_foreign_key(
        "fk_source_messages_import_batch_id",
        "source_messages",
        "import_batches",
        ["import_batch_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_source_messages_import_batch_id", "source_messages", ["import_batch_id"])
    op.create_check_constraint(
        "ck_source_messages_provenance",
        "source_messages",
        "(mail_connection_id IS NOT NULL AND ingestion_source_type = 'microsoft_graph') "
        "OR (mail_connection_id IS NULL AND ingestion_source_type = 'manual_import')",
    )

    op.drop_constraint("uq_source_message_connection_external_id", "source_messages", type_="unique")
    op.create_index(
        "uq_source_message_graph_external_id",
        "source_messages",
        ["mail_connection_id", "external_message_id"],
        unique=True,
        postgresql_where=sa.text("mail_connection_id IS NOT NULL"),
    )
    op.create_index(
        "uq_source_message_manual_sha256",
        "source_messages",
        ["institution_id", "source_file_sha256"],
        unique=True,
        postgresql_where=sa.text("source_file_sha256 IS NOT NULL"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    manual_count = bind.execute(
        sa.text("SELECT count(*) FROM source_messages WHERE mail_connection_id IS NULL")
    ).scalar()
    if manual_count and int(manual_count) > 0:
        raise RuntimeError(
            "Cannot downgrade 0006_manual_import_batches while manual-imported source_messages exist."
        )

    op.drop_index("uq_source_message_manual_sha256", table_name="source_messages")
    op.drop_index("uq_source_message_graph_external_id", table_name="source_messages")
    op.create_unique_constraint(
        "uq_source_message_connection_external_id",
        "source_messages",
        ["mail_connection_id", "external_message_id"],
    )
    op.drop_constraint("ck_source_messages_provenance", "source_messages", type_="check")
    op.drop_index("ix_source_messages_import_batch_id", table_name="source_messages")
    op.drop_constraint("fk_source_messages_import_batch_id", "source_messages", type_="foreignkey")
    op.drop_column("source_messages", "original_filename")
    op.drop_column("source_messages", "source_file_sha256")
    op.drop_column("source_messages", "import_batch_id")
    op.drop_column("source_messages", "ingestion_source_type")
    op.alter_column("source_messages", "mail_connection_id", existing_type=sa.Uuid(), nullable=False)

    op.drop_index("ix_import_batches_institution_id", table_name="import_batches")
    op.drop_table("import_batches")
