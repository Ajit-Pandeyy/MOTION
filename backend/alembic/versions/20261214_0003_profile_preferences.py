"""profile_preferences

Revision ID: 0003_profile_preferences
Revises: 0002_subcategory
Create Date: 2026-12-14
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_profile_preferences"
down_revision: Union[str, None] = "0002_subcategory"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("user_profiles", sa.Column("degree_program", sa.String(length=100), nullable=True))
    op.add_column("user_profiles", sa.Column("academic_year", sa.Integer(), nullable=True))
    op.add_column(
        "user_profiles",
        sa.Column("skills_json", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column("user_profiles", sa.Column("career_goals", sa.Text(), nullable=True))
    op.add_column(
        "user_profiles",
        sa.Column("preferences_json", sa.JSON(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("user_profiles", "preferences_json")
    op.drop_column("user_profiles", "career_goals")
    op.drop_column("user_profiles", "skills_json")
    op.drop_column("user_profiles", "academic_year")
    op.drop_column("user_profiles", "degree_program")
