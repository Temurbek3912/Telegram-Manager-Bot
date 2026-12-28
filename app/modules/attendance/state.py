"""Логика статусов посещаемости, отдельная от db/models.py по той же
причине, что и в hashtags/constants.py: этот модуль не должен тянуть за
собой SQLAlchemy, чтобы тестироваться без её установки.

"Не отмечен" в БД не хранится как отдельное значение — это просто
отсутствие записи AttendanceRecord для ребёнка в данной сессии (см.
handlers.py). Здесь UNMARKED существует только как значение по умолчанию
для случая "записи ещё нет".
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, field


class AttendanceStatus(str, enum.Enum):
    UNMARKED = "unmarked"
    PRESENT = "present"
    ABSENT = "absent"


def next_status(current: AttendanceStatus) -> AttendanceStatus:
    """Циклический переход при нажатии на имя ребёнка в перекличке:
    не отмечен -> присутствует -> отсутствует -> присутствует -> ...

    Не возвращаемся в UNMARKED через цикл специально: если ребёнка один раз
    отметили (в любую сторону), у него уже есть строка AttendanceRecord —
    "забыть" отметку через повторные нажатия не должно быть проще, чем
    один раз посмотреть в сводку и поправить явно.
    """
    if current in (AttendanceStatus.UNMARKED, AttendanceStatus.ABSENT):
        return AttendanceStatus.PRESENT
    return AttendanceStatus.ABSENT


def status_icon(status: AttendanceStatus) -> str:
    return {"unmarked": "⬜", "present": "✅", "absent": "❌"}[status.value]


@dataclass
class AttendanceSummary:
    present: list[str] = field(default_factory=list)
    absent: list[str] = field(default_factory=list)
    unmarked: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.present) + len(self.absent) + len(self.unmarked)


def build_summary(records: list[tuple[str, AttendanceStatus]]) -> AttendanceSummary:
    summary = AttendanceSummary()
    for name, status in records:
        if status == AttendanceStatus.PRESENT:
            summary.present.append(name)
        elif status == AttendanceStatus.ABSENT:
            summary.absent.append(name)
        else:
            summary.unmarked.append(name)
    return summary


def format_summary_text(summary: AttendanceSummary, language: str) -> str:
    def joined(names: list[str]) -> str:
        return f" — {', '.join(names)}" if names else ""

    if language == "uz":
        lines = [f"📋 Yo'qlama natijasi ({summary.total} ta bola):"]
        lines.append(f"✅ Bor: {len(summary.present)}{joined(summary.present)}")
        lines.append(f"❌ Yo'q: {len(summary.absent)}{joined(summary.absent)}")
        if summary.unmarked:
            lines.append(f"⬜ Belgilanmagan{joined(summary.unmarked)}")
        return "\n".join(lines)

    if language == "en":
        lines = [f"📋 Roll call results ({summary.total} children):"]
        lines.append(f"✅ Present: {len(summary.present)}{joined(summary.present)}")
        lines.append(f"❌ Absent: {len(summary.absent)}{joined(summary.absent)}")
        if summary.unmarked:
            lines.append(f"⬜ Unmarked{joined(summary.unmarked)}")
        return "\n".join(lines)

    lines = [f"📋 Итоги переклички ({summary.total} детей):"]
    lines.append(f"✅ Присутствуют: {len(summary.present)}{joined(summary.present)}")
    lines.append(f"❌ Отсутствуют: {len(summary.absent)}{joined(summary.absent)}")
    if summary.unmarked:
        lines.append(f"⬜ Не отмечены{joined(summary.unmarked)}")
    return "\n".join(lines)
