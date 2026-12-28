"""outer_middleware по той же причине, что и ModerationMiddleware и
NsfwFilterMiddleware (см. их docstring) — должен видеть КАЖДОЕ сообщение
раньше любого Router.

Команды (`/...`) исключены из проверки — тот же принцип, что и в
ModerationMiddleware: структурное взаимодействие с ботом (например,
`/warnings` или `/note` посреди ночи) не предмет ограничения тихих часов.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from app.db.base import get_session
from app.db.models import Group
from app.db.queries import get_member_role, is_module_enabled
from app.modules.quiet_hours import MODULE_KEY
from app.modules.quiet_hours.formatting import format_quiet_hours_deleted_notice
from app.modules.quiet_hours.logic import DEFAULT_QUIET_END, DEFAULT_QUIET_START, is_exempt, is_within_quiet_hours
from app.utils.timezone import TASHKENT_TZ


class QuietHoursMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        text = event.text or event.caption or ""
        # Команды ("/...") И поиск заметок ("#..." — см. app/modules/notes)
        # не считаются "шумом", который призваны гасить тихие часы: это
        # осознанное обращение к функции бота, а не чат ради чата. Без этого
        # исключения QuietHoursMiddleware удалял бы "#расписание" ночью
        # раньше, чем notes-роутер успел бы на него ответить — тихие часы
        # выполнены, но полезная функция сломана тем же способом.
        if text.startswith("/") or text.startswith("#"):
            return await handler(event, data)

        group_id = data.get("group_id")
        language = data.get("language", "ru")
        if group_id is None or event.from_user is None:
            return await handler(event, data)

        async with get_session() as session:
            if not await is_module_enabled(session, group_id, MODULE_KEY):
                return await handler(event, data)

            role = await get_member_role(session, group_id, event.from_user.id)
            if is_exempt(role):
                return await handler(event, data)

            group = await session.get(Group, group_id)
            start = group.quiet_hours_start or DEFAULT_QUIET_START
            end = group.quiet_hours_end or DEFAULT_QUIET_END

        now = datetime.now(TASHKENT_TZ).time()
        if not is_within_quiet_hours(now, start, end):
            return await handler(event, data)

        await event.delete()
        await event.answer(format_quiet_hours_deleted_notice(end, language))
        return  # сообщение удалено — дальше по цепочке обрабатывать нечего
