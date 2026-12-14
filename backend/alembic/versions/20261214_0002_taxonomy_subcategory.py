"""taxonomy_subcategory

Revision ID: 0002_subcategory
Revises: 0001_initial
Create Date: 2026-12-14
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_subcategory"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LEGACY_CATEGORY_MAP = {
    "hackathon": "hackathons_competitions",
    "internship": "internships_placements",
    "open_source": "career_opportunities",
    "workshop": "workshops_events",
    "event": "workshops_events",
    "administrative": "notices_administration",
    "achievement": "student_achievements",
    "other": "miscellaneous",
}


def upgrade() -> None:
    op.add_column("announcement_candidates", sa.Column("subcategory", sa.String(length=64), nullable=True))
    op.create_index("ix_announcement_candidates_subcategory", "announcement_candidates", ["subcategory"])

    op.add_column("announcements", sa.Column("subcategory", sa.String(length=64), nullable=True))
    op.create_index("ix_announcements_subcategory", "announcements", ["subcategory"])

    # Safe legacy category backfill
    for table in ("announcement_candidates", "announcements"):
        op.execute(
            sa.text(
                f"UPDATE {table} SET subcategory = 'open_source' "
                "WHERE category = 'open_source' AND subcategory IS NULL"
            )
        )
        for old_cat, new_cat in LEGACY_CATEGORY_MAP.items():
            op.execute(
                sa.text(f"UPDATE {table} SET category = :new_cat WHERE category = :old_cat").bindparams(
                    new_cat=new_cat, old_cat=old_cat
                )
            )


def downgrade() -> None:
    op.drop_index("ix_announcements_subcategory", table_name="announcements")
    op.drop_column("announcements", "subcategory")

    op.drop_index("ix_announcement_candidates_subcategory", table_name="announcement_candidates")
    op.drop_column("announcement_candidates", "subcategory")
