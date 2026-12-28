"""add quiet_hours columns to groups + notes table

Revision ID: 0006
Revises: 0005
Create Date: 2026-09-07
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("groups", sa.Column("quiet_hours_start", sa.Time(), nullable=True))
    op.add_column("groups", sa.Column("quiet_hours_end", sa.Time(), nullable=True))

    op.create_table(
        "notes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("created_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("group_id", "key", name="uq_group_note_key"),
    )


def downgrade() -> None:
    op.drop_table("notes")
    op.drop_column("groups", "quiet_hours_end")
    op.drop_column("groups", "quiet_hours_start")
