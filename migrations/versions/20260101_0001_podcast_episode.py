"""Create the podcast episode table.

Revision ID: 20260101_0001
Revises:
Create Date: 2026-01-01
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20260101_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "podcast_episode",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("is_sponsored", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sponsor_type", sa.String(length=32), nullable=True),
        sa.Column("sponsor_disclosure", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("endorsement_keywords", sa.JSON(), nullable=True),
        sa.Column("disclaimer_ack_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disclaimer_ack_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_podcast_episode_org_id", "podcast_episode", ["org_id"])
    op.create_index("ix_podcast_episode_site_id", "podcast_episode", ["site_id"])


def downgrade() -> None:
    op.drop_index("ix_podcast_episode_site_id", table_name="podcast_episode")
    op.drop_index("ix_podcast_episode_org_id", table_name="podcast_episode")
    op.drop_table("podcast_episode")
