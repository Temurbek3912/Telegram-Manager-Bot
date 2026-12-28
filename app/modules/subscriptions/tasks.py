"""Раз в день проверяет группы с истёкшей подпиской и принудительно
выключает премиум-модули (сейчас — только face_search, см.
app/modules/__init__.py::MODULE_REGISTRY, поле premium). Тот же
fail-closed принцип, что у compliance_confirmed() в face_search/consent.py:
без активной подписки премиум-модуль просто не должен быть включён,
а не "включён, но авось не используется".

Статус в БД (SubscriptionStatus) НЕ переводится в отдельное "expired" —
его нет, см. docstring в app/db/models.py. Эта задача не меняет status,
только реагирует на уже истёкший expires_at: находит группы, у которых
хоть один премиум-модуль всё ещё включён, а активной подписки уже нет.
"""
from __future__ import annotations

import asyncio

from aiogram import Bot
from sqlalchemy import select

from app.celery_app import celery_app
from app.config import get_settings
from app.db.base import get_session
from app.db.models import Group, ModuleSettings
from app.db.queries import group_has_active_subscription
from app.i18n.translator import Translator
from app.modules import MODULE_REGISTRY

_PREMIUM_MODULE_KEYS = [m.key for m in MODULE_REGISTRY if m.premium]


async def _disable_lapsed_premium_modules() -> int:
    """Возвращает количество групп, у которых что-то реально выключили —
    удобно для логов и для юнит-теста самого факта, что функция отрабатывает
    целиком (тот же приём, что в homework/tasks.py::_check_and_send)."""
    if not _PREMIUM_MODULE_KEYS:
        return 0  # нет ни одного premium-модуля — нечего проверять

    settings = get_settings()
    bot = Bot(token=settings.bot_token)
    affected_groups = 0

    try:
        async with get_session() as session:
            result = await session.execute(
                select(ModuleSettings).where(
                    ModuleSettings.module_key.in_(_PREMIUM_MODULE_KEYS), ModuleSettings.is_enabled.is_(True)
                )
            )
            enabled_rows = list(result.scalars())

            # Один и тот же group_id может встретиться у нескольких
            # премиум-модулей — не шлём уведомление дважды в одну группу.
            notified_groups: set[int] = set()

            for row in enabled_rows:
                if await group_has_active_subscription(session, row.group_id):
                    continue  # подписка активна — не трогаем

                row.is_enabled = False
                affected_groups += 1

                if row.group_id not in notified_groups:
                    notified_groups.add(row.group_id)
                    group = await session.get(Group, row.group_id)
                    if group is not None:
                        t = Translator(group.default_language)
                        await bot.send_message(group.telegram_chat_id, t.get("subscription.expired_notice"))

            await session.commit()
    finally:
        await bot.session.close()

    return affected_groups


@celery_app.task(name="app.modules.subscriptions.tasks.disable_lapsed_premium_modules")
def disable_lapsed_premium_modules() -> int:
    return asyncio.run(_disable_lapsed_premium_modules())
