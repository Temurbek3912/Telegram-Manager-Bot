"""Celery-задача: раз в день собирает и рассылает дайджест всем группам,
где модуль digest включён.

Тот же мост asyncio.run(), что и в app/modules/homework/tasks.py — см.
docstring там про причины.
"""
from __future__ import annotations

import asyncio

from aiogram import Bot
from sqlalchemy import select

from app.celery_app import celery_app
from app.config import get_settings
from app.db.base import get_session
from app.db.models import Group, ModuleSettings
from app.modules.digest import MODULE_KEY
from app.modules.digest.aggregation import format_digest_text
from app.modules.digest.collector import gather_digest_stats


async def _send_all_digests() -> int:
    settings = get_settings()
    bot = Bot(token=settings.bot_token)
    sent_count = 0

    try:
        async with get_session() as session:
            groups_result = await session.execute(
                select(Group)
                .join(ModuleSettings, ModuleSettings.group_id == Group.id)
                .where(ModuleSettings.module_key == MODULE_KEY, ModuleSettings.is_enabled.is_(True))
            )
            groups = list(groups_result.scalars())

            for group in groups:
                stats = await gather_digest_stats(session, group)
                text = format_digest_text(stats, group.default_language)
                await bot.send_message(group.telegram_chat_id, text)
                sent_count += 1
    finally:
        await bot.session.close()

    return sent_count


@celery_app.task(name="app.modules.digest.tasks.send_daily_digests")
def send_daily_digests() -> int:
    return asyncio.run(_send_all_digests())
