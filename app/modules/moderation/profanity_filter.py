"""Антимат — движок сопоставления. Список слов НЕ зашит в код.

Причины:
1. Что считается неприемлемым — решение владельца конкретной группы (сад,
   школа, вуз — разный контекст, разный уровень строгости), а не
   разработчика бота.
2. Список ругательств, вшитый в исходный код продукта, который разойдётся
   по многим организациям — плохая практика: его невозможно быстро
   поправить под конкретный язык/диалект/жалобу без деплоя новой версии.

Поэтому здесь только: нормализация текста (защита от обхода фильтра через
подмену букв и лишние пробелы) и загрузка списка слов из текстового файла
`wordlists/{language}.txt` — по одному слову на строку, с `#` для
комментариев. Файлы поставляются пустыми (см. wordlists/README.md) —
владелец продукта заполняет их сам, например готовым открытым словарём под
свой рынок, под свою ответственность за конкретные формулировки.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

WORDLISTS_DIR = Path(__file__).parent / "wordlists"

_LEET_MAP = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_TOKEN_PATTERN = re.compile(r"\w+", re.UNICODE)


@dataclass
class ProfanityVerdict:
    matched: bool
    confidence: str = "none"  # "high" | "low" | "none" (когда matched=False)
    matched_word: str | None = None


def _normalize_token(token: str) -> str:
    return token.lower().translate(_LEET_MAP)


def _tokenize(text: str) -> list[str]:
    return _TOKEN_PATTERN.findall(text)


@lru_cache
def load_wordlist(language: str) -> frozenset[str]:
    path = WORDLISTS_DIR / f"{language}.txt"
    if not path.exists():
        return frozenset()
    words = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.add(_normalize_token(line))
    return frozenset(words)


def check_text(text: str, wordlist: frozenset[str]) -> ProfanityVerdict:
    """Двухуровневая проверка:

    1. High confidence — нормализованный токен точно совпадает со словом из
       списка. Безопасно удалять сообщение автоматически.
    2. Low confidence — совпадение находится только после склейки всех
       токенов подряд (ловит обход вида "с у к а" по буквам). Есть реальный
       риск ложного срабатывания на стыке двух безобидных слов (это
       известное и неизбежное ограничение подстрочного поиска — та же
       природа проблемы, что и в знаменитом "Scunthorpe problem"), поэтому
       такой вердикт в handlers.py не должен приводить к автоматическому
       удалению — только к пометке для модератора.
    """
    if not wordlist:
        return ProfanityVerdict(False)

    tokens = [_normalize_token(t) for t in _tokenize(text)]
    for word in wordlist:
        if word in tokens:
            return ProfanityVerdict(True, "high", word)

    collapsed = "".join(tokens)
    for word in wordlist:
        if word and word in collapsed:
            return ProfanityVerdict(True, "low", word)

    return ProfanityVerdict(False)
