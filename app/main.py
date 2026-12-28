"""Точка входа. Запуск: `python -m app.main`.

Используется long polling, а не webhook — для MVP и разработки это проще
(не нужен публичный HTTPS-адрес). Переход на webhook понадобится в Фазе 4-5,
когда появится FastAPI-сервис для приёма колбэков от платёжных систем — тогда
бот и API будут жить в одном ASGI-процессе.
"""
from __future__ import annotations

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import get_settings
from app.middlewares import GroupContextMiddleware
from app.modules.attendance.handlers import router as attendance_router
from app.modules.autopost.handlers import router as autopost_router
from app.modules.children.handlers import router as children_router
from app.modules.digest.handlers import router as digest_router
from app.modules.face_search.handlers import router as face_search_router
from app.modules.face_search.middleware import FaceScanMiddleware
from app.modules.group_analytics.handlers import router as group_analytics_router
from app.modules.group_analytics.middleware import (
    GroupAnalyticsMembershipMiddleware,
    GroupAnalyticsMessageMiddleware,
)
from app.modules.hashtags.handlers import router as hashtags_router
from app.modules.homework.handlers import router as homework_router
from app.modules.media_antifraud.handlers import router as media_antifraud_router
from app.modules.mod_actions.handlers import router as mod_actions_router
from app.modules.moderation.handlers import router as moderation_captcha_router
from app.modules.moderation.middleware import ModerationMiddleware
from app.modules.notes.handlers import router as notes_router
from app.modules.nsfw_filter.middleware import NsfwFilterMiddleware
from app.modules.onboarding.handlers import router as onboarding_router
from app.modules.quiet_hours.handlers import router as quiet_hours_router
from app.modules.quiet_hours.middleware import QuietHoursMiddleware
from app.modules.settings_toggle.handlers import router as settings_router
from app.modules.subscriptions.handlers import router as subscriptions_router
from app.utils.logger import configure_logging, get_logger


def build_dispatcher() -> Dispatcher:
    """Вынесено из main() отдельной функцией, чтобы тесты (Фаза 2, когда
    появится pytest-asyncio в окружении с сетью) могли собрать Dispatcher
    без реального запуска polling.
    """
    dp = Dispatcher(storage=MemoryStorage())  # Redis-хранилище FSM — Фаза 2

    # Порядок важен: GroupContextMiddleware сначала резолвит group_id/db_user_id
    # (нужны всем остальным), затем пять message-level outer middleware —
    # ModerationMiddleware, NsfwFilterMiddleware, QuietHoursMiddleware,
    # FaceScanMiddleware, GroupAnalyticsMessageMiddleware — каждая должна
    # увидеть КАЖДОЕ сообщение раньше любого Router (см. docstring в
    # соответствующих middleware.py), поэтому ни одна из них не реализована
    # как Router. Порядок между собой этих пяти не важен — они реагируют на
    # непересекающиеся условия (спам/мат, фото, время суток, лица, счётчик
    # активности) и независимо решают, звать ли handler дальше.
    # FaceScanMiddleware и GroupAnalyticsMessageMiddleware — единственные,
    # которые НИКОГДА не блокируют сообщение (только индексируют/считают),
    # это тоже не создаёт конфликтов порядка.
    #
    # dp.chat_member.outer_middleware — отдельная цепочка от dp.message
    # (chat_member — другой тип апдейта, не конкурирует за message-роутеры,
    # см. комментарий у moderation_captcha_router ниже). Единственная
    # причина, по которой учёт входов/выходов сделан middleware, а не
    # вторым chat_member-обработчиком рядом с капчей: aiogram останавливается
    # на первом подошедшем хендлере и здесь тоже — см. "Спорное решение №11"
    # в ARCHITECTURE.md про ту же проблему с face_search_router.
    dp.update.outer_middleware(GroupContextMiddleware())
    dp.message.outer_middleware(ModerationMiddleware())
    dp.message.outer_middleware(NsfwFilterMiddleware())
    dp.message.outer_middleware(QuietHoursMiddleware())
    dp.message.outer_middleware(FaceScanMiddleware())
    dp.message.outer_middleware(GroupAnalyticsMessageMiddleware())
    dp.chat_member.outer_middleware(GroupAnalyticsMembershipMiddleware())

    # Порядок роутеров важен для команд/фильтров: onboarding должен успеть
    # создать Group, специфичные команды (/settings, /hashtags) должны
    # получить апдейт раньше общих фильтров (F.photo, F.text.startswith и
    # т.п.). face_search_router — ОБЯЗАТЕЛЬНО раньше media_antifraud_router:
    # у него есть FSM-стейт-фильтр F.photo (мастер /enroll_face ждёт
    # эталонное фото ребёнка), а у media_antifraud_router — безусловный
    # F.photo | F.document без проверки состояния. aiogram останавливается
    # на ПЕРВОМ подошедшем хендлере по порядку регистрации, а не по
    # специфичности — без этого порядка каждое эталонное фото ребёнка
    # уходило бы в антифрод-модуль вместо мастера регистрации лица.
    # notes_router — самый широкий текстовый фильтр (F.text.startswith("#"))
    # из всех роутеров, поэтому регистрируется последним среди
    # message-роутеров: любая более специфичная команда должна успеть
    # забрать апдейт первой.
    dp.include_router(onboarding_router)
    dp.include_router(children_router)
    dp.include_router(settings_router)
    dp.include_router(subscriptions_router)
    dp.include_router(hashtags_router)
    dp.include_router(digest_router)
    dp.include_router(homework_router)
    dp.include_router(attendance_router)
    dp.include_router(autopost_router)
    dp.include_router(mod_actions_router)
    dp.include_router(quiet_hours_router)
    dp.include_router(group_analytics_router)
    dp.include_router(face_search_router)
    dp.include_router(media_antifraud_router)
    dp.include_router(notes_router)
    dp.include_router(moderation_captcha_router)  # chat_member-Router — не конкурирует за message-апдейты

    return dp


async def main() -> None:
    configure_logging()
    logger = get_logger(component="main")
    settings = get_settings()

    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = build_dispatcher()

    logger.info("bot_starting", environment=settings.environment, languages=settings.languages)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
