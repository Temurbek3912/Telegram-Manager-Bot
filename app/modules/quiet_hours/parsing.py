"""Парсинг аргументов команды /quiet_hours: два времени через пробел,
например `22:00 07:00`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import time


@dataclass
class QuietHoursInput:
    start: time
    end: time


def _parse_time(raw: str) -> time | None:
    parts = raw.strip().split(":")
    if len(parts) != 2:
        return None
    try:
        hour, minute = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return time(hour, minute)


def parse_quiet_hours_args(raw_args: str) -> QuietHoursInput | None:
    tokens = raw_args.split()
    if len(tokens) != 2:
        return None

    start = _parse_time(tokens[0])
    end = _parse_time(tokens[1])
    if start is None or end is None:
        return None

    return QuietHoursInput(start=start, end=end)
