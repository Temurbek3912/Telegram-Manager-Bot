"""Единый middleware, который для любого апдейта (Message, CallbackQuery,
ChatMemberUpdated) резолвит группу и пользователя в БД и кладёт в data:

  group_id, group_title, language, db_user_id

Обработчики модулей объявляют эти имена как параметры функции — aiogram
подставит их автоматически из data. Это избавляет каждый модуль от
повторения одного и того же "найти группу по chat_id" кода.
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message, TelegramObject, User as TgUser

from app.db.base import get_session
from app.db.queries import get_or_create_group, get_or_create_user


def _extract_chat(event: TelegramObject):
    if isinstance(event, Message):
        return event.chat
    if isinstance(event, CallbackQuery):
        return event.message.chat if event.message else None
    if isinstance(event, ChatMemberUpdated):
        return event.chat
    return None


def _extract_user(event: TelegramObject) -> "TgUser | None":
    if isinstance(event, (Message, CallbackQuery, ChatMemberUpdated)):
        return event.from_user
    return None


class GroupContextMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        chat = _extract_chat(event)
        if chat is None or chat.type == "private":
            # Личные сообщения боту не имеют группового контекста — модули
            # Фазы 1 работают только внутри групп (см. onboarding.on_start_in_private)
            return await handler(event, data)

        tg_user = _extract_user(event)

        async with get_session() as session:
            group = await get_or_create_group(session, chat.id, chat.title or "Без названия")
            db_user_id = None
            if tg_user is not None:
                db_user = await get_or_create_user(session, tg_user.id, tg_user.full_name or str(tg_user.id))
                db_user_id = db_user.id
            await session.commit()

        data["group_id"] = group.id
        data["group_title"] = group.title
        data["language"] = group.default_language
        data["db_user_id"] = db_user_id

        return await handler(event, data)
