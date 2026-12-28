"""Сбор статистики для дайджеста. Отдельно от aggregation.py (чистое
форматирование) и переиспользуется и командой /digest_preview, и Celery-
задачей — чтобы не дублировать запросы в двух местах.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AttendanceRecord, AttendanceSession, Child, Group, Homework, MediaFile, ModerationEvent
from app.modules.digest.aggregation import AttendanceCounts, DigestStats
from app.utils.timezone import TASHKENT_TZ


def _today_bounds(today_local: date) -> tuple[datetime, datetime]:
    start = datetime.combine(today_local, time.min, tzinfo=TASHKENT_TZ)
    end = datetime.combine(today_local, time.max, tzinfo=TASHKENT_TZ)
    return start, end


async def gather_digest_stats(session: AsyncSession, group: Group, today_local: date | None = None) -> DigestStats:
    today_local = today_local or datetime.now(TASHKENT_TZ).date()
    start, end = _today_bounds(today_local)

    photos_result = await session.execute(
        select(MediaFile.category, func.count())
        .where(MediaFile.group_id == group.id, MediaFile.created_at.between(start, end))
        .group_by(MediaFile.category)
    )
    photos_by_category = {category.value: count for category, count in photos_result.all()}

    duplicates_result = await session.execute(
        select(func.count())
        .select_from(MediaFile)
        .where(
            MediaFile.group_id == group.id,
            MediaFile.created_at.between(start, end),
            MediaFile.is_duplicate_of.is_not(None),
        )
    )
    duplicates_flagged = duplicates_result.scalar_one()

    homework_posted_result = await session.execute(
        select(func.count())
        .select_from(Homework)
        .where(Homework.group_id == group.id, Homework.created_at.between(start, end))
    )
    homework_posted_today = homework_posted_result.scalar_one()

    now_utc = datetime.now(timezone.utc)
    homework_due_result = await session.execute(
        select(func.count())
        .select_from(Homework)
        .where(
            Homework.group_id == group.id,
            Homework.deadline > now_utc,
            Homework.deadline <= now_utc + timedelta(hours=24),
        )
    )
    homework_due_within_24h = homework_due_result.scalar_one()

    attendance_counts = None
    session_result = await session.execute(
        select(AttendanceSession).where(
            AttendanceSession.group_id == group.id, AttendanceSession.session_date == today_local
        )
    )
    attendance_session = session_result.scalar_one_or_none()
    if attendance_session is not None:
        records_result = await session.execute(
            select(AttendanceRecord.status, func.count())
            .where(AttendanceRecord.session_id == attendance_session.id)
            .group_by(AttendanceRecord.status)
        )
        counts = {status.value: count for status, count in records_result.all()}
        present, absent = counts.get("present", 0), counts.get("absent", 0)

        children_count_result = await session.execute(
            select(func.count())
            .select_from(Child)
            .where(Child.group_id == group.id, Child.consent_given_at.is_not(None))
        )
        total_children = children_count_result.scalar_one()
        unmarked = max(total_children - present - absent, 0)
        attendance_counts = AttendanceCounts(present=present, absent=absent, unmarked=unmarked)

    moderation_result = await session.execute(
        select(func.count())
        .select_from(ModerationEvent)
        .where(ModerationEvent.group_id == group.id, ModerationEvent.created_at.between(start, end))
    )
    moderation_actions = moderation_result.scalar_one()

    return DigestStats(
        stats_date=today_local,
        photos_by_category=photos_by_category,
        duplicates_flagged=duplicates_flagged,
        homework_posted_today=homework_posted_today,
        homework_due_within_24h=homework_due_within_24h,
        attendance=attendance_counts,
        moderation_actions=moderation_actions,
    )
