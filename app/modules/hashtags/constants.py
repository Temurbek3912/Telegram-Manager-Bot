"""Единый источник правды по хэштегам.

Решение: хэштег — это не переводимый UI-текст, а стабильный идентификатор
для поиска по чату (Ctrl+F по #дз работает одинаково для родителя с русским
интерфейсом и с узбекским). Поэтому в отличие от остальных строк хэштеги не
берутся из Translator — они здесь, в одном месте, на одном языке.
"""
from __future__ import annotations

import enum


class Topic(str, enum.Enum):
    FOOD = "food"
    HOMEWORK = "homework"
    PAYMENT = "payment"
    EVENT = "event"
    IMPORTANT = "important"


HASHTAGS: dict[Topic, str] = {
    Topic.FOOD: "#питание",
    Topic.HOMEWORK: "#дз",
    Topic.PAYMENT: "#оплата",
    Topic.EVENT: "#мероприятие",
    Topic.IMPORTANT: "#важное",
}

# Категории медиафайлов (app.db.models.MediaCategory) не идентичны темам
# хэштегов один-в-один: например, video_report по смыслу — тоже "мероприятие".
# Строковые значения используются вместо прямого импорта модели, чтобы этот
# модуль не тянул за собой SQLAlchemy — он должен оставаться testable в изоляции.
MEDIA_CATEGORY_TO_TOPIC: dict[str, Topic] = {
    "food": Topic.FOOD,
    "homework": Topic.HOMEWORK,
    "event": Topic.EVENT,
    "video_report": Topic.EVENT,
}


def hashtag_for(topic: Topic) -> str:
    return HASHTAGS[topic]


def append_hashtag(text: str, topic: Topic) -> str:
    """Добавляет хэштег в конец текста, если его там ещё нет.

    Идемпотентно: повторный вызов на уже помеченном тексте не задублирует тег
    (это важно, если пользователь отредактирует и переотправит сообщение).
    """
    tag = hashtag_for(topic)
    if tag in text:
        return text
    return f"{text}\n\n{tag}" if text.strip() else tag
