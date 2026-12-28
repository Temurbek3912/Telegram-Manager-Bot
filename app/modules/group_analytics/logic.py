"""Арифметика для /analytics — без SQLAlchemy, тестируется напрямую.
handlers.py достаёт сырые строки из БД (события join/leave, дневные
счётчики сообщений) и передаёт сюда уже как простые Python-структуры.
"""
from __future__ import annotations


def net_membership_change(event_types: list[str]) -> int:
    """+1 за каждый join, -1 за каждый leave — чистый прирост участников за
    период. Порядок событий в списке не важен, считаем сумму, не строим
    график по дням здесь (день-в-день график — по желанию, отдельная
    функция, если понадобится; пока /analytics показывает только итог за
    период, см. формулировку в formatting.py)."""
    net = 0
    for event_type in event_types:
        if event_type == "join":
            net += 1
        elif event_type == "leave":
            net -= 1
    return net


def rank_top_active(counts: dict[str, int], limit: int = 5) -> list[tuple[str, int]]:
    """Сортировка по убыванию счётчика, топ N. dict, а не список пар — вызов
    со стороны handlers.py естественно строит именно словарь (имя участника
    -> сумма сообщений), сортировку делаем здесь одним местом, а не в
    каждом вызывающем коде."""
    return sorted(counts.items(), key=lambda pair: pair[1], reverse=True)[:limit]


def total_and_average(daily_counts: list[int]) -> tuple[int, float]:
    """(сумма, среднее в день) — используется для "N сообщений за период,
    в среднем M в день" в /analytics. average = 0.0 для пустого списка, а
    не ZeroDivisionError — за период без данных корректно показать "0"."""
    if not daily_counts:
        return 0, 0.0
    total = sum(daily_counts)
    return total, total / len(daily_counts)


_PRESENT_STATUSES = frozenset({"member", "administrator", "creator", "restricted"})
_ABSENT_STATUSES = frozenset({"left", "kicked"})


def classify_membership_transition(old_status: str, new_status: str) -> str | None:
    """"join" / "leave" / None (переход между статусами, не пересекающий
    границу "в группе / не в группе" — например, member -> administrator,
    это повышение роли, не вход и не выход).

    Шире, чем просто `new_status == "member"` (так фильтрует капча, см.
    app/modules/moderation/handlers.py) — учитывает и случай, когда
    человека добавили сразу администратором, минуя статус member. Для
    капчи такое упрощение оправдано (речь только про "нужна ли проверка
    новому обычному участнику"), для счётчика роста — нет, там важно не
    потерять ни одного реального входа."""
    was_present = old_status in _PRESENT_STATUSES
    is_present = new_status in _PRESENT_STATUSES

    if not was_present and is_present:
        return "join"
    if was_present and not is_present:
        return "leave"
    return None
