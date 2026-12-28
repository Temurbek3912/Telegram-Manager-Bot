"""Логика "какие напоминания пора отправить" — намеренно отделена от БД и
Celery (см. tasks.py). Функция ничего не знает про SQLAlchemy или очередь
задач: только "дедлайн + текущее время + что уже отправлено -> что слать
сейчас". Это позволяет протестировать всю логику окон напоминаний без
единого мока БД.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

# (метка, за сколько до дедлайна срабатывает), от дальнего окна к ближнему
REMINDER_WINDOWS: list[tuple[str, timedelta]] = [
    ("24h", timedelta(hours=24)),
    ("3h", timedelta(hours=3)),
    ("1h", timedelta(hours=1)),
]


@dataclass
class ReminderState:
    sent_24h: bool = False
    sent_3h: bool = False
    sent_1h: bool = False

    def is_sent(self, label: str) -> bool:
        return bool(getattr(self, f"sent_{label}"))


def due_reminders(deadline: datetime, now: datetime, state: ReminderState) -> list[str]:
    """Какие метки напоминаний нужно отправить прямо сейчас.

    Осознанное решение: если проверка не запускалась долго (бот/воркер
    был выключен) и сразу несколько окон уже "просрочены", возвращаются
    ВСЕ ещё не отправленные — то есть родитель может получить и 24ч-, и
    3ч-напоминание почти одновременно после простоя. Это лучше, чем тихо
    потерять напоминание вовсе: пропущенное уведомление о дедлайне — гораздо
    более неприятная ошибка, чем два сообщения подряд.
    """
    if now >= deadline:
        return []
    time_left = deadline - now
    return [label for label, window in REMINDER_WINDOWS if time_left <= window and not state.is_sent(label)]
