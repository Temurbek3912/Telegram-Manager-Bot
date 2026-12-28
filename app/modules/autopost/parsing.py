"""Парсинг аргументов команды /schedule.

Формат: `/schedule ДД.ММ.ГГГГ ЧЧ:ММ | Текст поста`

Дата стоит ПЕРЕД разделителем, а не после, в отличие от /homework
(`Название | Описание | Дата`). Это не стилистическая случайность: текст
поста — это произвольное сообщение для группы, которое сам по себе может
содержать символ "|" (списки, таблицы, просто пунктуация), а название и
описание ДЗ на практике — короткая строка без него. Раз дата — единственная
часть с гарантированно предсказуемым форматом, разбор берёт её с начала через
`partition` (разделение только по ПЕРВОМУ "|"), а всё остальное, включая
любые дальнейшие "|", уходит в текст без потерь.

Только текст, без вложений (фото/документы) — сознательное ограничение
первой версии. Хранить file_id полученного сейчас фото и переслать его через
много часов/дней сильно рискованнее с точки зрения простоты, чем это
кажется: сам file_id остаётся валидным, но у отправки уже нет "живого"
апдейта от пользователя, на который можно ответить в случае ошибки — только
Celery-задача в фоне. Текстовые посты полностью самодостаточны для этого
сценария (анонсы, напоминания-объявления, дважды повторить дедлайн своими
словами и т.п.); если понадобятся медиа-вложения — это последующая, отдельно
обсуждаемая доработка, а не часть текущей задачи.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.utils.timezone import TASHKENT_TZ

_SCHEDULE_FORMAT = "%d.%m.%Y %H:%M"

# Тот же практический потолок, что и у самого Telegram (sendMessage,
# длина текста) — проверяем на входе, чтобы ответить понятной ошибкой
# сразу, а не узнать о лимите постфактум из FAILED-статуса после того,
# как Celery-задача попробует отправить пост через много часов.
MAX_TEXT_LENGTH = 4096


@dataclass
class ScheduledPostInput:
    scheduled_at: datetime  # timezone-aware, Asia/Tashkent
    text: str


def parse_schedule_args(raw_args: str) -> ScheduledPostInput | None:
    """Возвращает None при любой ошибке формата — вызывающий код
    (handlers.py) отвечает пользователю понятным текстом с примером, как и
    везде в проекте (см. app/modules/homework/parsing.py).
    """
    date_part, separator, text_part = raw_args.partition("|")
    if not separator:
        return None

    date_str = date_part.strip()
    text = text_part.strip()

    if not text or len(text) > MAX_TEXT_LENGTH:
        return None

    try:
        naive_dt = datetime.strptime(date_str, _SCHEDULE_FORMAT)
    except ValueError:
        return None

    scheduled_at = naive_dt.replace(tzinfo=TASHKENT_TZ)
    return ScheduledPostInput(scheduled_at=scheduled_at, text=text)


def is_in_past(scheduled_at: datetime, now: datetime) -> bool:
    """Вынесено отдельной функцией (а не инлайн-сравнением в handlers.py,
    как для /homework) намеренно: пропущенная здесь ошибка не видна сразу —
    пользователь узнает о ней только через дни, когда пост должен был уйти,
    а не ушёл. Достаточно важно, чтобы стоило юнит-теста, а не только
    ручной проверки."""
    return scheduled_at <= now
