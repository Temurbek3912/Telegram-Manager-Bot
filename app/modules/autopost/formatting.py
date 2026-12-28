"""Форматирование текстов автопостинга. Отдельно от handlers.py/tasks.py по
той же причине, что и app/modules/homework/formatting.py — тестируемость без
aiogram/SQLAlchemy.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

_PREVIEW_LENGTH = 60


@dataclass
class ScheduledPostSummary:
    """Минимум полей из ScheduledPost, нужный для отображения — так
    formatting.py не зависит от db/models.py (SQLAlchemy) и остаётся чистой
    логикой."""

    id: int
    text: str
    scheduled_at: datetime


def truncate_preview(text: str, max_length: int = _PREVIEW_LENGTH) -> str:
    single_line = " ".join(text.split())
    if len(single_line) <= max_length:
        return single_line
    return single_line[: max_length - 1].rstrip() + "…"


def format_confirmation(scheduled_at: datetime, language: str) -> str:
    when = scheduled_at.strftime("%d.%m.%Y %H:%M")
    texts = {
        "ru": f"✅ Пост запланирован на {when} (время Ташкента).",
        "uz": f"✅ Post rejalashtirildi: {when} (Toshkent vaqti bilan) yuboriladi.",
        "en": f"✅ Post scheduled for {when} (Tashkent time).",
    }
    return texts.get(language, texts["ru"])


def format_scheduled_list(posts: list[ScheduledPostSummary], language: str, module_enabled: bool = True) -> str:
    if not posts:
        empty = {
            "ru": "Запланированных постов нет.",
            "uz": "Rejalashtirilgan postlar yo'q.",
            "en": "No scheduled posts.",
        }
        return empty.get(language, empty["ru"])

    headers = {
        "ru": "🗓 Запланированные посты:",
        "uz": "🗓 Rejalashtirilgan postlar:",
        "en": "🗓 Scheduled posts:",
    }
    lines = [headers.get(language, headers["ru"])]
    if not module_enabled:
        # Без этого предупреждения список выглядел бы так, будто эти посты
        # обязательно уйдут по расписанию — на деле send_due_scheduled_posts
        # (tasks.py) отменит их всех, увидев выключенный модуль, в момент
        # наступления времени отправки (см. docstring ScheduledPost).
        warnings = {
            "ru": "⚠️ Модуль автопостинга сейчас выключен — эти посты НЕ будут отправлены, пока вы не включите его в /settings.",
            "uz": "⚠️ Avtoposting moduli hozir o'chirilgan — /settings orqali yoqmaguningizcha bu postlar YUBORILMAYDI.",
            "en": "⚠️ The auto-posting module is currently off — these posts will NOT be sent until you turn it on in /settings.",
        }
        lines.append(warnings.get(language, warnings["ru"]))
    for post in posts:
        when = post.scheduled_at.strftime("%d.%m.%Y %H:%M")
        preview = truncate_preview(post.text)
        lines.append(f"#{post.id} — {when} — {preview}")
    return "\n".join(lines)


def format_cancelled(post_id: int, language: str) -> str:
    texts = {
        "ru": f"🚫 Пост #{post_id} отменён.",
        "uz": f"🚫 #{post_id} post bekor qilindi.",
        "en": f"🚫 Post #{post_id} cancelled.",
    }
    return texts.get(language, texts["ru"])
