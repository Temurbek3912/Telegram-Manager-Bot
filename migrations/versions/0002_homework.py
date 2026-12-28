"""add homework table

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-05
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "homework",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("created_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reminder_24h_sent", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("reminder_3h_sent", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("reminder_1h_sent", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_homework_group_deadline", "homework", ["group_id", "deadline"])


def downgrade() -> None:
    op.drop_index("ix_homework_group_deadline", table_name="homework")
    op.drop_table("homework")
