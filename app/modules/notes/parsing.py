"""Парсинг для заметок: нормализация ключа, разбор `/note_add ключ | текст`,
и распознавание сообщения-триггера вида `#ключ`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

MAX_KEY_LENGTH = 64  # совпадает с String(64) в app/db/models.py::Note.key

# Буквы (латиница и кириллица), цифры, подчёркивание — без пробелов и "#"
# внутри самого ключа (сам "#" — это то, что пользователь печатает перед
# ключом в группе, не часть значения, хранимого в БД).
_KEY_PATTERN = re.compile(r"^[a-zA-Zа-яА-ЯёЁ0-9_]+$")


@dataclass
class NoteInput:
    key: str
    text: str


def normalize_key(raw: str) -> str:
    return raw.strip().lstrip("#").lower()


def is_valid_key(key: str) -> bool:
    return bool(key) and len(key) <= MAX_KEY_LENGTH and bool(_KEY_PATTERN.match(key))


def parse_note_add_args(raw_args: str) -> NoteInput | None:
    key_part, separator, text_part = raw_args.partition("|")
    if not separator:
        return None

    key = normalize_key(key_part)
    text = text_part.strip()
    if not is_valid_key(key) or not text:
        return None

    return NoteInput(key=key, text=text)


def extract_hashtag_trigger(message_text: str) -> str | None:
    """Возвращает нормализованный ключ, если всё сообщение целиком — один
    хэштег ("#правила", ничего больше), иначе None. Намеренно строго: если
    хэштег — часть более длинного сообщения ("посмотрите #правила плиз"),
    это НЕ триггер — иначе обычная переписка с упоминанием похожего слова
    начала бы засорять чат ответами бота на каждое совпадение.
    """
    stripped = message_text.strip()
    if not stripped.startswith("#"):
        return None
    key = normalize_key(stripped)
    if not is_valid_key(key):
        return None
    return key
