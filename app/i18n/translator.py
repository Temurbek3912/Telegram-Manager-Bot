"""Простой JSON-based i18n. Никакого gettext/babel — компиляция .mo избыточна
для двух языков и текстов, которые правит не переводчик-профессионал, а сам
разработчик или владелец группы через админку в будущем (Фаза 5).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LOCALES_DIR = Path(__file__).parent / "locales"
FALLBACK_LANGUAGE = "ru"


@lru_cache
def _load_locale(language: str) -> dict[str, str]:
    path = LOCALES_DIR / f"{language}.json"
    if not path.exists():
        if language == FALLBACK_LANGUAGE:
            raise FileNotFoundError(f"Fallback locale file missing: {path}")
        return _load_locale(FALLBACK_LANGUAGE)
    with path.open(encoding="utf-8") as f:
        return json.load(f)


class Translator:
    """Использование: `t = Translator("uz"); t.get("onboarding.welcome")`."""

    def __init__(self, language: str) -> None:
        self.language = language

    def get(self, key: str, **params: object) -> str:
        locale = _load_locale(self.language)
        if key not in locale:
            # Мягкий фолбэк: не роняем бота из-за отсутствия перевода,
            # но явно видно в тексте, что перевод не найден — легко заметить в QA.
            locale = _load_locale(FALLBACK_LANGUAGE)
            text = locale.get(key, f"[[missing:{key}]]")
        else:
            text = locale[key]
        if params:
            text = text.format(**params)
        return text


def available_languages() -> list[str]:
    return sorted(p.stem for p in LOCALES_DIR.glob("*.json"))
