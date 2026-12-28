"""Парсинг длительности для /mute: `30m`, `2h`, `1d`.

Формат сознательно проще, чем у /schedule или /homework (там даты) — мьют
почти всегда задают в единицах "минуты/часы/дни", а не конкретной датой:
никто не мьютит "до 14:30 15 сентября", обычно это "на полчаса" или
"на день". Если понадобится точная дата — не проблема добавить формат
ДД.ММ.ГГГГ ЧЧ:ММ по образцу autopost/parsing.py, но пока не запрошено.
"""
from __future__ import annotations

from datetime import timedelta

_UNIT_SECONDS = {"m": 60, "h": 3600, "d": 86400}

DEFAULT_MUTE_DURATION = timedelta(hours=1)

# Телеграм трактует until_date дальше ~366 дней как "навсегда" — но даже
# 30 дней уже достаточно для "очень долгого мьюта" в контексте школьного
# чата; более длинный ввод молча обрезается до потолка, а не отклоняется,
# чтобы опечатка в количестве не превращалась в ошибку формата.
MAX_MUTE_DURATION = timedelta(days=30)


def parse_duration(raw: str) -> timedelta | None:
    """Возвращает None при пустой строке или нераспознанном формате —
    вызывающий код (handlers.py) в этом случае обязан сам решить, что
    делать (обычно — использовать DEFAULT_MUTE_DURATION, если аргумент
    вовсе не был передан, либо показать ошибку, если что-то было введено,
    но не распозналось)."""
    raw = raw.strip().lower()
    if not raw:
        return None

    unit = raw[-1]
    if unit not in _UNIT_SECONDS:
        return None

    try:
        amount = int(raw[:-1])
    except ValueError:
        return None

    if amount <= 0:
        return None

    duration = timedelta(seconds=amount * _UNIT_SECONDS[unit])
    return min(duration, MAX_MUTE_DURATION)
