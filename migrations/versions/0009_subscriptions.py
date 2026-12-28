"""add subscriptions table (Фаза 3 — подписка организации)

Revision ID: 0009
Revises: 0008
Create Date: 2026-09-26
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

subscription_status = sa.Enum("active", "cancelled", name="subscriptionstatus")
payment_provider = sa.Enum("manual", "click", "payme", "uzum", name="paymentprovider")


def upgrade() -> None:
    subscription_status.create(op.get_bind(), checkfirst=True)
    payment_provider.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False, unique=True),
        sa.Column("status", subscription_status, nullable=False, server_default="active"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payment_provider", payment_provider, nullable=False, server_default="manual"),
        sa.Column("external_reference", sa.String(255), nullable=True),
        sa.Column("activated_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("subscriptions")
    subscription_status.drop(op.get_bind(), checkfirst=True)
    payment_provider.drop(op.get_bind(), checkfirst=True)
