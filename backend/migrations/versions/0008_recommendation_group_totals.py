"""Store Matcher candidate counts by programme.

Revision ID: 0008_rec_group_totals
Revises: 0007_rec_item_label
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008_rec_group_totals"
down_revision = "0007_rec_item_label"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("recommendation_runs", sa.Column("group_totals", JSONB), schema="core")


def downgrade() -> None:
    op.drop_column("recommendation_runs", "group_totals", schema="core")
