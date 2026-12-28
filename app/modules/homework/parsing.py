"""Парсинг аргументов команды /homework.

Формат: `/homework Название | Описание | ДД.ММ.ГГГГ ЧЧ:ММ`
Описание не обязательно: `/homework Название | ДД.ММ.ГГГГ ЧЧ:ММ` тоже работает.

Простой pipe-разделённый формат вместо FSM-мастера — сознательный выбор для
Фазы 2: учитель обычно публикует ДЗ быстро, между делом; отдельный
пошаговый диалог (как онбординг) добавил бы 3-4 лишних сообщения на каждое
задание. Если в будущем формат окажется неудобным — можно добавить FSM-режим
`/homework` без аргументов как альтернативный вход, не ломая этот.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.utils.timezone import TASHKENT_TZ

_DEADLINE_FORMAT = "%d.%m.%Y %H:%M"


@dataclass
class HomeworkInput:
    title: str
    description: str | None
    deadline: datetime  # timezone-aware, Asia/Tashkent


def parse_homework_args(raw_args: str) -> HomeworkInput | None:
    """Возвращает None при любой ошибке формата — вызывающий код (handlers.py)
    отвечает пользователю понятным текстом с примером, а не падает с traceback.
    """
    parts = [p.strip() for p in raw_args.split("|")]

    if len(parts) == 2:
        title, deadline_str = parts
        description = None
    elif len(parts) == 3:
        title, description, deadline_str = parts
        description = description or None
    else:
        return None

    if not title:
        return None

    try:
        naive_deadline = datetime.strptime(deadline_str, _DEADLINE_FORMAT)
    except ValueError:
        return None

    deadline = naive_deadline.replace(tzinfo=TASHKENT_TZ)
    return HomeworkInput(title=title, description=description, deadline=deadline)
