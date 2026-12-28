"""add group_analytics tables (membership events, member daily activity)

Revision ID: 0008
Revises: 0007
Create Date: 2026-09-10
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "group_membership_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("event_type", sa.String(8), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_group_membership_events_group_id", "group_membership_events", ["group_id"])

    op.create_table(
        "member_daily_activity",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("activity_date", sa.Date, nullable=False),
        sa.Column("message_count", sa.Integer, nullable=False, server_default="0"),
        sa.UniqueConstraint("group_id", "user_id", "activity_date", name="uq_member_daily_activity"),
    )
    op.create_index("ix_member_daily_activity_group_date", "member_daily_activity", ["group_id", "activity_date"])


def downgrade() -> None:
    op.drop_index("ix_member_daily_activity_group_date", table_name="member_daily_activity")
    op.drop_table("member_daily_activity")
    op.drop_index("ix_group_membership_events_group_id", table_name="group_membership_events")
    op.drop_table("group_membership_events")
