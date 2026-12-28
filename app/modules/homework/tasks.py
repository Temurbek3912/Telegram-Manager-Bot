"""Celery-задача: раз в 15 минут проверяет все ещё не закрытые ДЗ и
отправляет напоминания, окна которых наступили (см. reminders.py).

Celery-воркеры синхронные по умолчанию, а наш DB-слой (SQLAlchemy async) и
Bot (aiogram, тоже async) — асинхронные. Мост между ними — `asyncio.run()`
внутри задачи; для такой частоты (раз в 15 минут, не тысячи RPS) этого
достаточно и не требует отдельного async-воркера (arq и т.п.) ради одной
задачи.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from aiogram import Bot
from sqlalchemy import or_, select

from app.celery_app import celery_app
from app.config import get_settings
from app.db.base import get_session
from app.db.models import Group, Homework
from app.modules.homework.formatting import format_reminder_message
from app.modules.homework.reminders import ReminderState, due_reminders


async def _check_and_send() -> int:
    """Возвращает количество реально отправленных напоминаний — удобно для
    логов и для юнит-теста самого факта, что функция отрабатывает целиком.
    """
    settings = get_settings()
    bot = Bot(token=settings.bot_token)
    now = datetime.now(timezone.utc)
    sent_count = 0

    try:
        async with get_session() as session:
            result = await session.execute(
                select(Homework).where(
                    Homework.deadline > now,
                    or_(
                        Homework.reminder_24h_sent.is_(False),
                        Homework.reminder_3h_sent.is_(False),
                        Homework.reminder_1h_sent.is_(False),
                    ),
                )
            )
            homeworks = list(result.scalars())

            # Группы подгружаем по мере надобности и кешируем в рамках одного
            # прогона — обычно один и тот же group_id встречается у нескольких ДЗ.
            group_cache: dict[int, Group] = {}

            for homework in homeworks:
                state = ReminderState(
                    sent_24h=homework.reminder_24h_sent,
                    sent_3h=homework.reminder_3h_sent,
                    sent_1h=homework.reminder_1h_sent,
                )
                labels = due_reminders(homework.deadline, now, state)
                if not labels:
                    continue

                if homework.group_id not in group_cache:
                    group_cache[homework.group_id] = await session.get(Group, homework.group_id)
                group = group_cache[homework.group_id]
                if group is None:
                    continue  # группа удалена — пропускаем осиротевшее ДЗ

                for label in labels:
                    text = format_reminder_message(homework.title, homework.deadline, label, group.default_language)
                    await bot.send_message(group.telegram_chat_id, text)
                    setattr(homework, f"reminder_{label}_sent", True)
                    sent_count += 1

            await session.commit()
    finally:
        await bot.session.close()

    return sent_count


@celery_app.task(name="app.modules.homework.tasks.check_homework_reminders")
def check_homework_reminders() -> int:
    return asyncio.run(_check_and_send())
