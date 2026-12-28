"""Парсинг аргумента /grant_subscription: одно положительное целое число
дней, например `30`.
"""
from __future__ import annotations


def parse_grant_days(raw_args: str) -> int | None:
    token = raw_args.strip()
    if not token.isdigit():
        return None
    days = int(token)
    if days <= 0 or days > 3650:  # верхняя граница — защита от опечатки
        # (лишний ноль: 300000 вместо 30) и хранить exps_at на столетия
        # вперёд бессмысленно; при реальной потребности больше 10 лет —
        # это уже не опечатка, разберёмся отдельно, а не молча примем.
        return None
    return days
