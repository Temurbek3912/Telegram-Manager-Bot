"""Пресеты диапазона дат для /find_child.

Отдельный модуль от handlers.py по той же причине, что и everywhere else в
проекте — тестируемость без aiogram/SQLAlchemy. RANGE_CODES задаёт и набор
допустимых кодов, и порядок кнопок в клавиатуре — единственный источник
истины, чтобы порядок в UI и список валидных callback_data не могли
разъехаться.
"""
from __future__ import annotations

from datetime import datetime, timedelta

# (код, дней) — порядок совпадает с порядком кнопок в клавиатуре.
# "all" не в днях, обрабатывается отдельно (в БД не всегда есть
# отметка времени старше определённого момента — это просто "без фильтра").
_RANGE_DAYS: dict[str, int] = {
    "1d": 1,
    "3d": 3,
    "7d": 7,
    "10d": 10,
    "30d": 30,
}

RANGE_CODES: tuple[str, ...] = ("1d", "3d", "7d", "10d", "30d", "all")


def is_valid_range_code(code: str) -> bool:
    return code in RANGE_CODES


def range_cutoff(code: str, now: datetime) -> datetime | None:
    """None означает «без нижней границы» (весь период) — вызывающий код
    должен пропустить фильтр по дате, а не сравнивать с None."""
    if code == "all":
        return None
    days = _RANGE_DAYS.get(code)
    if days is None:
        raise ValueError(f"Unknown range code: {code!r}")
    return now - timedelta(days=days)
