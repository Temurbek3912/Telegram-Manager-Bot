"""Проверка "сейчас тихие часы?" и кто от них освобождён.

Роли — строковые литералы, а не импорт UserRole из app.db.models, по той же
причине, что и в app/modules/mod_actions/permissions.py: этот файл должен
остаться тестируемым без SQLAlchemy (см. её docstring для подробностей).
"""
from __future__ import annotations

from datetime import time

DEFAULT_QUIET_START = time(22, 0)
DEFAULT_QUIET_END = time(7, 0)

# OWNER/ADMIN/TEACHER — не PARENT/STUDENT. Это ШИРЕ, чем MODERATOR_ROLES в
# mod_actions (там только OWNER/ADMIN) — намеренно: тихие часы про снижение
# шума, а не про дисциплину, и учителю может быть нужно написать срочное
# объявление ("завтра занятий нет") в любое время суток, даже не будучи
# модератором в смысле warn/mute/ban.
EXEMPT_ROLES = ("owner", "admin", "teacher")


def is_exempt(role: str | None) -> bool:
    return role in EXEMPT_ROLES


def is_within_quiet_hours(now: time, start: time, end: time) -> bool:
    """Работает и для обычного интервала (start < end, например 13:00–14:00),
    и для интервала через полночь (start > end, например 22:00–07:00) — оба
    случая нужны: ночной тихий час почти всегда переходит через полночь,
    но, например, "тихий час" для дневного сна в детском саду (13:00-15:00)
    — нет.
    """
    if start == end:
        # Вырожденный случай (00:00-00:00 и т.п.) трактуем как "весь день
        # тихие часы" — редкий, но осмысленный выбор владельца, а не ошибка.
        return True
    if start < end:
        return start <= now < end
    return now >= start or now < end
