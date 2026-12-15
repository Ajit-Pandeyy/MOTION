"""media_assets

Revision ID: 0007_media_assets
Revises: 0006_manual_import_batches
Create Date: 2026-12-15
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_media_assets"
down_revision: Union[str, None] = "0006_manual_import_batches"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "media_assets",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=False, unique=True),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("is_likely_non_content", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "sha256", name="uq_media_asset_institution_sha256"),
    )
    op.create_index("ix_media_assets_institution_id", "media_assets", ["institution_id"])

    op.create_table(
        "source_message_media",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "source_message_id",
            sa.Uuid(),
            sa.ForeignKey("source_messages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "media_asset_id",
            sa.Uuid(),
            sa.ForeignKey("media_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("content_id", sa.String(length=255), nullable=True),
        sa.Column("ingestion_source_type", sa.String(length=32), nullable=False, server_default="manual_import"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_message_id", "media_asset_id", name="uq_source_message_media_pair"),
    )
    op.create_index("ix_source_message_media_source_message_id", "source_message_media", ["source_message_id"])
    op.create_index("ix_source_message_media_media_asset_id", "source_message_media", ["media_asset_id"])

    op.create_table(
        "candidate_media",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "candidate_id",
            sa.Uuid(),
            sa.ForeignKey("announcement_candidates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "media_asset_id",
            sa.Uuid(),
            sa.ForeignKey("media_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_selected", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("candidate_id", "media_asset_id", name="uq_candidate_media_pair"),
    )
    op.create_index("ix_candidate_media_candidate_id", "candidate_media", ["candidate_id"])
    op.create_index("ix_candidate_media_media_asset_id", "candidate_media", ["media_asset_id"])

    op.create_table(
        "announcement_media",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column(
            "announcement_id",
            sa.Uuid(),
            sa.ForeignKey("announcements.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "media_asset_id",
            sa.Uuid(),
            sa.ForeignKey("media_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("moderation_status", sa.String(length=32), nullable=False, server_default="approved"),
        sa.Column(
            "approved_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("announcement_id", "media_asset_id", name="uq_announcement_media_pair"),
    )
    op.create_index("ix_announcement_media_announcement_id", "announcement_media", ["announcement_id"])
    op.create_index("ix_announcement_media_media_asset_id", "announcement_media", ["media_asset_id"])


def downgrade() -> None:
    op.drop_index("ix_announcement_media_media_asset_id", table_name="announcement_media")
    op.drop_index("ix_announcement_media_announcement_id", table_name="announcement_media")
    op.drop_table("announcement_media")

    op.drop_index("ix_candidate_media_media_asset_id", table_name="candidate_media")
    op.drop_index("ix_candidate_media_candidate_id", table_name="candidate_media")
    op.drop_table("candidate_media")

    op.drop_index("ix_source_message_media_media_asset_id", table_name="source_message_media")
    op.drop_index("ix_source_message_media_source_message_id", table_name="source_message_media")
    op.drop_table("source_message_media")

    op.drop_index("ix_media_assets_institution_id", table_name="media_assets")
    op.drop_table("media_assets")
