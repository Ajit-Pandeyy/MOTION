"""auth_status_roles

Revision ID: 0004_auth_status_roles
Revises: 0003_profile_preferences
Create Date: 2026-12-14
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_auth_status_roles"
down_revision: Union[str, None] = "0003_profile_preferences"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(length=255), nullable=True))
    op.add_column(
        "users",
        sa.Column("account_status", sa.String(length=32), nullable=False, server_default="pending_approval"),
    )
    op.add_column(
        "users",
        sa.Column("session_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("users", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("approved_by_user_id", sa.Uuid(), nullable=True))
    op.add_column("users", sa.Column("decision_reason", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))

    op.create_foreign_key(
        "fk_users_approved_by_user_id",
        "users",
        "users",
        ["approved_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_users_account_status",
        "users",
        "account_status IN ('pending_approval', 'approved', 'rejected', 'suspended')",
    )
    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('student', 'moderator', 'admin')",
    )
    op.create_index(
        "ix_users_institution_account_status",
        "users",
        ["institution_id", "account_status", "created_at"],
    )

    op.add_column(
        "user_profiles",
        sa.Column("cohort_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("user_profiles", "cohort_verified")
    op.drop_index("ix_users_institution_account_status", table_name="users")
    op.drop_constraint("ck_users_role", "users", type_="check")
    op.drop_constraint("ck_users_account_status", "users", type_="check")
    op.drop_constraint("fk_users_approved_by_user_id", "users", type_="foreignkey")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "decision_reason")
    op.drop_column("users", "approved_by_user_id")
    op.drop_column("users", "approved_at")
    op.drop_column("users", "session_version")
    op.drop_column("users", "account_status")
    op.drop_column("users", "password_hash")
