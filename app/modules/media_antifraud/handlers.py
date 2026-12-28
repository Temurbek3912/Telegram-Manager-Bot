"""Обработчики модуля media_antifraud.

Поток обработки входящего фото:
1. Проверить, включён ли модуль для группы (middleware уже положил
   ModuleSettings в контекст — см. app/main.py).
2. Скачать файл у Telegram.
3. Посчитать dHash, сравнить с базой файлов этой группы за окно N дней
   (settings.antifraud_dedup_window_days) — основной сигнал.
4. Извлечь EXIF как вспомогательный сигнал (может быть пустым — это ок).
5. Наложить водяной знак, сохранить файл и запись в БД.
6. Ответить пользователю: принято / похоже на дубликат.

Этот файл — единственный в модуле, который зависит от aiogram и от БД;
dedup.py, exif_utils.py и watermark.py намеренно от них не зависят и
поэтому покрыты юнит-тестами напрямую (см. tests/test_media_antifraud.py).
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select

from app.config import get_settings
from app.db.base import get_session
from app.db.models import MediaCategory, MediaFile
from app.db.queries import is_module_enabled
from app.i18n.translator import Translator
from app.modules.media_antifraud import MODULE_KEY
from app.modules.media_antifraud.dedup import compute_dhash, is_duplicate
from app.modules.media_antifraud.exif_utils import extract_exif
from app.modules.media_antifraud.watermark import add_watermark

router = Router(name=MODULE_KEY)

# Telegram file_id (особенно для фото в высоком разрешении и для документов)
# нередко длиннее 64 байт — лимита на callback_data целиком. Поэтому в
# callback_data кладём не сам file_id, а короткий одноразовый токен, а сам
# file_id на несколько секунд кладём в FSM-хранилище пользователя. Это не
# "для краткости" — это исправление реальной проблемы, которая иначе привела
# бы к падению бота в проде при отправке фото с длинным file_id.
_FSM_TOKEN_PREFIX = "antifraud_file:"


def _category_keyboard(token: str, language: str) -> InlineKeyboardBuilder:
    t = Translator(language)
    builder = InlineKeyboardBuilder()
    for category in MediaCategory:
        if category is MediaCategory.OTHER:
            continue
        label = t.get(f"category.{category.value}")
        builder.button(text=label, callback_data=f"antifraud_cat:{category.value}:{token}")
    builder.adjust(2)
    return builder


@router.message(F.photo | F.document)
async def on_media_received(
    message: Message, bot: Bot, db_user_id: int, group_id: int, language: str, state: FSMContext
) -> None:
    """Точка входа. `db_user_id`, `group_id`, `language` прокидываются общим
    middleware (см. app/middlewares.py) — здесь модуль не занимается их поиском.
    """
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            return  # модуль выключен владельцем — бот не реагирует на медиа вообще

    t = Translator(language)
    file_id = message.photo[-1].file_id if message.photo else message.document.file_id

    token = secrets.token_hex(4)  # 8 символов — с запасом укладывается в 64 байта callback_data
    await state.update_data(**{f"{_FSM_TOKEN_PREFIX}{token}": file_id})

    builder = _category_keyboard(token, language)
    await message.answer(t.get("antifraud.choose_category"), reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("antifraud_cat:"))
async def on_category_chosen(
    callback: CallbackQuery,
    bot: Bot,
    db_user_id: int,
    group_id: int,
    group_title: str,
    language: str,
    state: FSMContext,
) -> None:
    t = Translator(language)
    _, category_value, token = callback.data.split(":", 2)
    category = MediaCategory(category_value)

    data = await state.get_data()
    file_id = data.get(f"{_FSM_TOKEN_PREFIX}{token}")
    if file_id is None:
        # Токен истёк (перезапуск бота с MemoryStorage) или кнопка нажата
        # повторно после обработки — просим прислать фото заново, а не падаем.
        await callback.answer(t.get("antifraud.token_expired"), show_alert=True)
        return

    settings = get_settings()
    received_at = datetime.now(timezone.utc)

    file_info = await bot.get_file(file_id)
    file_bytes_io = await bot.download_file(file_info.file_path)
    file_bytes = file_bytes_io.read()

    new_hash = compute_dhash(file_bytes)
    exif = extract_exif(file_bytes)

    duplicate_match: MediaFile | None = None
    window_start = received_at - timedelta(days=settings.antifraud_dedup_window_days)

    async with get_session() as session:
        candidates = await session.execute(
            select(MediaFile).where(
                MediaFile.group_id == group_id,
                MediaFile.category == category,
                MediaFile.created_at >= window_start,
            )
        )
        for existing in candidates.scalars():
            if is_duplicate(new_hash, existing.phash, threshold=settings.antifraud_dedup_threshold):
                duplicate_match = existing
                break

        storage_path = f"{settings.media_storage_path}/{group_id}/{file_info.file_unique_id}.jpg"
        add_watermark(file_bytes, group_title=group_title, received_at=received_at, output_path=storage_path)

        media_file = MediaFile(
            group_id=group_id,
            uploader_user_id=db_user_id,
            category=category,
            telegram_file_id=file_id,
            telegram_file_unique_id=file_info.file_unique_id,
            phash=new_hash,
            exif_datetime=exif.datetime_original,
            exif_gps_lat=exif.gps_lat,
            exif_gps_lon=exif.gps_lon,
            is_duplicate_of=duplicate_match.id if duplicate_match else None,
            watermarked=True,
            storage_path=storage_path,
        )
        session.add(media_file)
        await session.commit()

    data.pop(f"{_FSM_TOKEN_PREFIX}{token}", None)
    await state.set_data(data)

    if duplicate_match:
        days_ago = (received_at - duplicate_match.created_at).days
        await callback.message.answer(t.get("antifraud.duplicate_detected", days_ago=days_ago))
    else:
        if not exif.has_exif:
            await callback.message.answer(t.get("antifraud.no_exif_warning"))
        await callback.message.answer(
            t.get("antifraud.accepted", category=t.get(f"category.{category.value}"))
        )
    await callback.answer()
