"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-09-05
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


organization_type = sa.Enum(
    "kindergarten", "school", "university", "company", "other", name="organizationtype"
)
user_role = sa.Enum("owner", "admin", "teacher", "parent", "student", name="userrole")
media_category = sa.Enum("food", "event", "homework", "video_report", "other", name="mediacategory")
moderation_action = sa.Enum("warn", "mute", "kick", "ban", name="moderationaction")
collection_status = sa.Enum("open", "closed", name="collectionstatus")


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in (organization_type, user_role, media_category, moderation_action, collection_status):
        enum_type.create(bind, checkfirst=True)

    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("org_type", organization_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("telegram_user_id", sa.Integer, nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("username", sa.String(255), nullable=True),
        sa.Column("language", sa.String(8), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_telegram_user_id", "users", ["telegram_user_id"], unique=True)

    op.create_table(
        "groups",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("telegram_chat_id", sa.Integer, nullable=False),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("default_language", sa.String(8), nullable=False, server_default="ru"),
        sa.Column("onboarding_completed", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_groups_telegram_chat_id", "groups", ["telegram_chat_id"], unique=True)

    op.create_table(
        "group_memberships",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("group_id", "user_id", name="uq_group_user"),
    )

    op.create_table(
        "children",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("parent_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "module_settings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("module_key", sa.String(64), nullable=False),
        sa.Column("is_enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("updated_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("group_id", "module_key", name="uq_group_module"),
    )

    op.create_table(
        "media_files",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("uploader_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category", media_category, nullable=False),
        sa.Column("telegram_file_id", sa.String(255), nullable=False),
        sa.Column("telegram_file_unique_id", sa.String(255), nullable=False),
        sa.Column("phash", sa.String(64), nullable=False),
        sa.Column("exif_datetime", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exif_gps_lat", sa.Float, nullable=True),
        sa.Column("exif_gps_lon", sa.Float, nullable=True),
        sa.Column("is_duplicate_of", sa.Integer, sa.ForeignKey("media_files.id"), nullable=True),
        sa.Column("duplicate_distance", sa.Integer, nullable=True),
        sa.Column("watermarked", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("storage_path", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_media_files_telegram_file_unique_id", "media_files", ["telegram_file_unique_id"])
    op.create_index("ix_media_files_phash", "media_files", ["phash"])

    op.create_table(
        "moderation_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("target_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("actor_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("action", moderation_action, nullable=False),
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "collections",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("group_id", sa.Integer, sa.ForeignKey("groups.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("target_amount", sa.Float, nullable=True),
        sa.Column("currency", sa.String(8), nullable=False, server_default="UZS"),
        sa.Column("status", collection_status, nullable=False, server_default="open"),
        sa.Column("created_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "contributions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("collection_id", sa.Integer, sa.ForeignKey("collections.id"), nullable=False),
        sa.Column("payer_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("amount", sa.Float, nullable=False),
        sa.Column("receipt_telegram_file_id", sa.String(255), nullable=True),
        sa.Column("confirmed_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("payment_provider", sa.String(32), nullable=True),
        sa.Column("provider_txn_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("contributions")
    op.drop_table("collections")
    op.drop_table("moderation_events")
    op.drop_table("media_files")
    op.drop_table("module_settings")
    op.drop_table("children")
    op.drop_table("group_memberships")
    op.drop_table("groups")
    op.drop_table("users")
    op.drop_table("organizations")

    bind = op.get_bind()
    for enum_type in (collection_status, moderation_action, media_category, user_role, organization_type):
        enum_type.drop(bind, checkfirst=True)
