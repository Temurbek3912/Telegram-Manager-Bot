from __future__ import annotations

from datetime import time


def _fmt(t: time) -> str:
    return t.strftime("%H:%M")


def format_quiet_hours_set(start: time, end: time, language: str) -> str:
    texts = {
        "ru": f"🌙 Тихие часы настроены: {_fmt(start)}–{_fmt(end)} (время Ташкента).",
        "uz": f"🌙 Tinch soatlar sozlandi: {_fmt(start)}–{_fmt(end)} (Toshkent vaqti).",
        "en": f"🌙 Quiet hours set: {_fmt(start)}–{_fmt(end)} (Tashkent time).",
    }
    return texts.get(language, texts["ru"])


def format_quiet_hours_deleted_notice(end: time, language: str) -> str:
    texts = {
        "ru": f"🌙 Сейчас тихие часы. Напишите сообщение после {_fmt(end)}.",
        "uz": f"🌙 Hozir tinch soatlar. Xabaringizni ertalab {_fmt(end)} dan keyin yozing.",
        "en": f"🌙 It's quiet hours right now. Please send your message after {_fmt(end)}.",
    }
    return texts.get(language, texts["ru"])


def format_invalid_quiet_hours(language: str) -> str:
    texts = {
        "ru": "Формат: /quiet_hours ЧЧ:ММ ЧЧ:ММ, например /quiet_hours 22:00 07:00.",
        "uz": "Format: /quiet_hours SS:DD SS:DD, masalan /quiet_hours 22:00 07:00.",
        "en": "Format: /quiet_hours HH:MM HH:MM, e.g. /quiet_hours 22:00 07:00.",
    }
    return texts.get(language, texts["ru"])


def format_only_owner(language: str) -> str:
    texts = {
        "ru": "Настраивать тихие часы может только владелец группы.",
        "uz": "Tinch soatlarni faqat guruh egasi sozlashi mumkin.",
        "en": "Only the group owner can set quiet hours.",
    }
    return texts.get(language, texts["ru"])


def format_module_disabled(language: str) -> str:
    texts = {
        "ru": "Модуль тихих часов выключен. Владелец может включить его в /settings.",
        "uz": "Tinch soatlar moduli o'chirilgan. Egasi uni /settings orqali yoqishi mumkin.",
        "en": "The quiet hours module is off. The owner can turn it on in /settings.",
    }
    return texts.get(language, texts["ru"])
