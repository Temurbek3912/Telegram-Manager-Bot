"""Middleware, а не Router-обработчик — сознательное архитектурное решение.

Причина: aiogram останавливает распространение апдейта на первом
подошедшем по фильтрам обработчике. Если бы антиспам/антимат были обычным
`@router.message(F.text | F.caption)` в роутере, зарегистрированном после
media_antifraud — фото со спам-подписью забрал бы media_antifraud (у него
фильтр `F.photo`, который тоже matches) и антиспам эту подпись никогда бы
не увидел. Middleware оборачивает ВЕСЬ пайплайн обработки апдейта, поэтому
гарантированно видит сообщение раньше, чем любой Router до него доберётся —
независимо от порядка include_router() и будущих новых модулей.

Если сообщение помечено как спам/мат (high confidence) — удаляем и НЕ
вызываем внутренний handler вообще: дальше по цепочке (антифрод, хэштеги)
обрабатывать уже нечего, сообщение удалено.

Осознанное упрощение Фазы 2 (аналогично MemoryStorage у FSM в main.py):
флуд-детекция хранится in-memory, а не в Redis — не переживает рестарт
бота и не работает при нескольких инстансах за балансировщиком. Для одного
процесса (типичный размер этого продукта на старте) этого достаточно;
переход на Redis — замена словаря на `redis.zadd`/`redis.expire`, без
изменения решающей логики в spam_filter.py.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from app.db.base import get_session
from app.db.models import ModerationAction, ModerationEvent
from app.db.queries import is_module_enabled
from app.modules.moderation import ANTISPAM_KEY, ANTISWEAR_KEY
from app.modules.moderation.profanity_filter import check_text, load_wordlist
from app.modules.moderation.spam_filter import evaluate_message

_recent_messages: dict[tuple[int, int], list[datetime]] = {}


async def _log_event(session, *, group_id: int, target_user_id: int, action: ModerationAction, reason: str) -> None:
    session.add(
        ModerationEvent(
            group_id=group_id,
            target_user_id=target_user_id,
            actor_user_id=None,  # None = решение принял бот, не человек-модератор
            action=action,
            reason=reason,
        )
    )
    await session.commit()


class ModerationMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        text = event.text or event.caption or ""
        if text.startswith("/"):
            # Команды боту (/settings, /homework и т.п.) — не предмет
            # модерации: это структурное взаимодействие с ботом, а не
            # бытовой чат. Иначе, например, /homework с 2-3 ссылками на
            # материалы (нормальный кейс для учителя) может быть удалён
            # антиспамом раньше, чем дойдёт до своего обработчика.
            return await handler(event, data)

        group_id = data.get("group_id")
        db_user_id = data.get("db_user_id")
        # group_id/db_user_id кладёт GroupContextMiddleware — она должна
        # быть зарегистрирована раньше (см. app/main.py). Их отсутствие
        # означает личный чат или сбой middleware выше — просто пропускаем.
        if not text or group_id is None or db_user_id is None:
            return await handler(event, data)

        async with get_session() as session:
            antispam_on = await is_module_enabled(session, group_id, ANTISPAM_KEY)
            antiswear_on = await is_module_enabled(session, group_id, ANTISWEAR_KEY)

            if not antispam_on and not antiswear_on:
                return await handler(event, data)

            if antispam_on:
                key = (event.chat.id, event.from_user.id)
                timestamps = _recent_messages.setdefault(key, [])
                timestamps.append(datetime.now(timezone.utc))
                del timestamps[:-10]  # не даём списку расти бесконечно

                verdict = evaluate_message(text, recent_timestamps=timestamps)
                if verdict.is_spam:
                    await event.delete()
                    await _log_event(
                        session,
                        group_id=group_id,
                        target_user_id=db_user_id,
                        action=ModerationAction.WARN,
                        reason=f"antispam: {', '.join(verdict.reasons)}",
                    )
                    return  # сообщение удалено — дальше по цепочке нечего обрабатывать

            if antiswear_on:
                wordlist = load_wordlist(event.from_user.language_code or "ru")
                verdict = check_text(text, wordlist)
                # Автоудаление — только при высокой уверенности. "low"
                # (совпадение только после склейки токенов) не удаляет
                # сообщение — см. docstring profanity_filter.check_text про
                # риск ложных срабатываний на стыке двух безобидных слов.
                if verdict.matched and verdict.confidence == "high":
                    await event.delete()
                    await _log_event(
                        session,
                        group_id=group_id,
                        target_user_id=db_user_id,
                        action=ModerationAction.WARN,
                        reason=f"antiswear: {verdict.matched_word}",
                    )
                    return

        return await handler(event, data)
