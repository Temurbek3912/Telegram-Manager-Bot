from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.i18n.translator import Translator


def cancel_keyboard(language: str, callback_data: str = "common_cancel") -> InlineKeyboardMarkup:
    """Единая кнопка отмены для любых FSM-мастеров (онбординг, будущие
    мастера Фазы 2-3), чтобы не дублировать разметку в каждом модуле.
    """
    t = Translator(language)
    builder = InlineKeyboardBuilder()
    builder.button(text=t.get("common.cancel"), callback_data=callback_data)
    return builder.as_markup()
