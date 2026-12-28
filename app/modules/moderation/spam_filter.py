"""Эвристики антиспама.

Пороги — параметры функций, а не константы в коде: когда появится веб-панель
(Фаза 5), владелец сможет настраивать чувствительность под свою группу без
правки кода бота.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

_URL_PATTERN = re.compile(
    r"https?://\S+"
    r"|www\.\S+"
    r"|t\.me/\S+"
    # Голый домен без протокола (site.uz, spam.com) — реальный способ обхода
    # фильтра простым удалением "http://"/"www.". Ограничен списком частых
    # TLD, а не любым "слово.слово", чтобы не путать с сокращениями вида
    # "им.Навои" или разделёнными точкой инициалами.
    r"|\b[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.(?:com|net|org|ru|uz|io|me|co|info|biz|ly|xyz|shop)\b",
    re.IGNORECASE,
)
_INVITE_LINK_PATTERN = re.compile(r"(t\.me/(joinchat|\+)|telegram\.me/joinchat)", re.IGNORECASE)


@dataclass
class SpamVerdict:
    is_spam: bool
    reasons: list[str] = field(default_factory=list)


def count_links(text: str) -> int:
    return len(_URL_PATTERN.findall(text))


def contains_invite_link(text: str) -> bool:
    """Инвайт-ссылки в чужие группы/каналы — самый частый паттерн спама в
    учебных Telegram-чатах (боты зазывают в "группу для взрослых" и т.п.)."""
    return bool(_INVITE_LINK_PATTERN.search(text))


def is_flooding(recent_timestamps: list[datetime], *, window_seconds: int = 10, max_messages: int = 5) -> bool:
    """recent_timestamps — метки времени последних сообщений пользователя
    (включая текущее), отсортированные по возрастанию. Хранение и обновление
    этого списка — забота вызывающего кода (в проде — Redis с TTL, здесь —
    только решающая логика, см. handlers.py).
    """
    if len(recent_timestamps) < max_messages:
        return False
    window_start = recent_timestamps[-1] - timedelta(seconds=window_seconds)
    recent_count = sum(1 for ts in recent_timestamps if ts >= window_start)
    return recent_count >= max_messages


def evaluate_message(
    text: str, *, recent_timestamps: list[datetime] | None = None, max_links: int = 2
) -> SpamVerdict:
    reasons: list[str] = []

    if contains_invite_link(text):
        reasons.append("invite_link")

    link_count = count_links(text)
    if link_count > max_links:
        reasons.append(f"too_many_links:{link_count}")

    if recent_timestamps and is_flooding(recent_timestamps):
        reasons.append("flooding")

    return SpamVerdict(is_spam=bool(reasons), reasons=reasons)
