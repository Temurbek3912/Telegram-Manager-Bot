"""Проверка введённого имени ребёнка. Отдельно от handlers.py, чтобы
тестироваться без aiogram/FSM.
"""
from __future__ import annotations

_MIN_LENGTH = 2
_MAX_LENGTH = 100


def is_valid_child_name(raw_name: str) -> bool:
    name = raw_name.strip()
    if not (_MIN_LENGTH <= len(name) <= _MAX_LENGTH):
        return False
    if name.startswith("/"):
        return False  # похоже на случайно отправленную команду, а не имя
    # Хотя бы одна буква (любого алфавита) — отсекает ввод одних цифр/emoji.
    return any(ch.isalpha() for ch in name)
