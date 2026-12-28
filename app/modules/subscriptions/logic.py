"""Чистая логика подписки — без SQLAlchemy/aiogram, полностью тестируется
юнит-тестами. Живая проверка "активна ли подписка прямо сейчас" — это
group_has_active_subscription в app/db/queries.py (там нужна сессия БД);
здесь — только арифметика дат, которая от сессии не зависит.
"""
from __future__ import annotations

from datetime import datetime, timedelta


def days_remaining(expires_at: datetime, now: datetime) -> int:
    """Округление вверх: если до истечения 30 часов, это "1 день", а не
    "0 дней" — иначе в последний день подписки /subscribe показывал бы
    "0 дней осталось" ещё до полуночи, что выглядело бы как уже истёкшая
    подписка, хотя она формально ещё активна."""
    remaining = expires_at - now
    if remaining.total_seconds() <= 0:
        return 0
    whole_days = remaining.days
    if remaining.seconds > 0 or remaining.microseconds > 0:
        whole_days += 1
    return whole_days


def compute_new_expiry(current_expires_at: datetime | None, days_to_add: int, now: datetime) -> datetime:
    """Продление ото "какая дата позже": если подписка ещё активна —
    добавляем дни к текущему expires_at (не теряем уже оплаченное время);
    если истекла или её не было — считаем от now. Без этого повторный
    /grant_subscription на ещё активную подписку "обнулял" бы уже
    оплаченный остаток вместо того, чтобы прибавить сверху."""
    base = current_expires_at if current_expires_at and current_expires_at > now else now
    return base + timedelta(days=days_to_add)
