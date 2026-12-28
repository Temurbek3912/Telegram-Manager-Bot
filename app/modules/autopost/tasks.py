"""Celery-задача: раз в минуту проверяет ScheduledPost с наступившим
scheduled_at и отправляет их. Тот же мост asyncio.run(), что и в
app/modules/homework/tasks.py и app/modules/digest/tasks.py — см. docstring
там про причины.

Отличие от homework/tasks.py: ошибка отправки одного поста (бот удалён из
группы, чат заблокирован и т.п.) оборачивается в try/except и не прерывает
обработку остальных постов в этом же прогоне — при рассылке по многим
группам единственная "мёртвая" группа не должна блокировать доставку
остальным. Это сознательное усиление по сравнению с прецедентом в
homework/tasks.py, а не переписывание его — тот файл трогать не нужно,
пока в нём не найдена конкретная проблема на практике.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from aiogram import Bot
from sqlalchemy import select

from app.celery_app import celery_app
from app.config import get_settings
from app.db.base import get_session
from app.db.models import Group, ScheduledPost, ScheduledPostStatus
from app.db.queries import is_module_enabled
from app.modules.autopost import MODULE_KEY
from app.utils.logger import get_logger

logger = get_logger(component="autopost_task")


async def _send_due_posts() -> tuple[int, int, int]:
    """Возвращает (отправлено, отменено, провалено) — удобно для логов и для
    того, чтобы в будущем юнит-тест мог проверить сам факт полного прогона
    (сейчас, как и для homework/digest, эта функция не покрыта юнит-тестами
    в песочнице — нужен реальный aiogram/SQLAlchemy, см. HANDOFF.md)."""
    settings = get_settings()
    bot = Bot(token=settings.bot_token)
    now = datetime.now(timezone.utc)
    sent_count = 0
    cancelled_count = 0
    failed_count = 0

    try:
        async with get_session() as session:
            result = await session.execute(
                select(ScheduledPost).where(
                    ScheduledPost.status == ScheduledPostStatus.PENDING,
                    ScheduledPost.scheduled_at <= now,
                )
            )
            due_posts = list(result.scalars())

            group_cache: dict[int, Group | None] = {}

            for post in due_posts:
                if post.group_id not in group_cache:
                    group_cache[post.group_id] = await session.get(Group, post.group_id)
                group = group_cache[post.group_id]

                if group is None:
                    post.status = ScheduledPostStatus.CANCELLED  # группа удалена
                    cancelled_count += 1
                    continue

                if not await is_module_enabled(session, post.group_id, MODULE_KEY):
                    # Владелец мог выключить модуль ПОСЛЕ планирования поста —
                    # это явный сигнал "не публикуй", а не "поставь на паузу"
                    # (см. docstring ScheduledPost в app/db/models.py).
                    post.status = ScheduledPostStatus.CANCELLED
                    cancelled_count += 1
                    logger.info("scheduled_post_cancelled_module_disabled", post_id=post.id, group_id=post.group_id)
                    continue

                try:
                    await bot.send_message(group.telegram_chat_id, post.text)
                except Exception as exc:  # noqa: BLE001 — любая ошибка Telegram API не должна ронять весь прогон
                    post.status = ScheduledPostStatus.FAILED
                    failed_count += 1
                    logger.warning(
                        "scheduled_post_send_failed", post_id=post.id, group_id=post.group_id, error=str(exc)
                    )
                    continue

                post.status = ScheduledPostStatus.SENT
                post.sent_at = now
                sent_count += 1

            await session.commit()
    finally:
        await bot.session.close()

    return sent_count, cancelled_count, failed_count


@celery_app.task(name="app.modules.autopost.tasks.send_due_scheduled_posts")
def send_due_scheduled_posts() -> tuple[int, int, int]:
    return asyncio.run(_send_due_posts())
