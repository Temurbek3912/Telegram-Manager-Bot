from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.i18n.translator import Translator
from app.modules.hashtags import MODULE_KEY  # noqa: F401  (реэкспорт для реестра)

router = Router(name="hashtags")


@router.message(Command("hashtags"))
async def on_hashtags_command(message: Message, language: str) -> None:
    """Справочник хэштегов доступен всегда, независимо от того, включён ли
    auto_hashtag — это просто список-подсказка, а не активная функция.
    """
    t = Translator(language)
    await message.answer(t.get("hashtags.title"))
