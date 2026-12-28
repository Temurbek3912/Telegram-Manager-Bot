"""add scheduled_posts table (deferred autoposting)

Revision ID: 0005
Revises: 0004
Create Date: 2026-09-06
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

scheduled_post_status = sa.Enum("pending", "sent", "cancelled", "failed", name="scheduledpoststatus")


def upgrade() -> None:
    scheduled_post_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "scheduled_posts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("created_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", scheduled_post_status, nullable=False, server_default="pending"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_scheduled_posts_scheduled_at", "scheduled_posts", ["scheduled_at"])


def downgrade() -> None:
    op.drop_index("ix_scheduled_posts_scheduled_at", table_name="scheduled_posts")
    op.drop_table("scheduled_posts")
    scheduled_post_status.drop(op.get_bind(), checkfirst=True)
