"""Форматирование текстов, связанных с ДЗ.

Вынесено из handlers.py и tasks.py в отдельный модуль — одна и та же
функция используется и при публикации задания, и (в другом месте) при
отправке напоминания, и должна быть тестируема без aiogram/Celery.
"""
from __future__ import annotations

from datetime import datetime

from app.modules.hashtags.constants import Topic, append_hashtag

_REMINDER_LABELS = {
    "ru": {"24h": "через 24 часа", "3h": "через 3 часа", "1h": "через 1 час"},
    "uz": {"24h": "24 soatdan keyin", "3h": "3 soatdan keyin", "1h": "1 soatdan keyin"},
    "en": {"24h": "in 24 hours", "3h": "in 3 hours", "1h": "in 1 hour"},
}
_DEADLINE_LABEL = {"ru": "Дедлайн", "uz": "Muddat", "en": "Deadline"}


def format_homework_post(title: str, description: str | None, deadline: datetime, language: str) -> str:
    lines = [f"📚 {title}"]
    if description:
        lines.append(description)
    deadline_label = _DEADLINE_LABEL.get(language, _DEADLINE_LABEL["ru"])
    lines.append(f"\n⏰ {deadline_label}: {deadline.strftime('%d.%m.%Y %H:%M')}")
    return append_hashtag("\n".join(lines), Topic.HOMEWORK)


def format_reminder_message(title: str, deadline: datetime, label: str, language: str) -> str:
    labels = _REMINDER_LABELS.get(language, _REMINDER_LABELS["ru"])
    when = labels.get(label, label)
    deadline_str = deadline.strftime("%d.%m.%Y %H:%M")
    if language == "uz":
        return f"⏰ Eslatma: «{title}» topshirish muddati {when} tugaydi (muddat: {deadline_str})"
    if language == "en":
        return f"⏰ Reminder: \u00ab{title}\u00bb is due {when} (deadline: {deadline_str})"
    return f"⏰ Напоминание: «{title}» нужно сдать {when} (дедлайн: {deadline_str})"
