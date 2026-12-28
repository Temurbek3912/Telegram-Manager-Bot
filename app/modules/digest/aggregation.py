"""Форматирование текста дайджеста из уже собранной статистики.

Сознательное решение: посещаемость в дайджесте показывается ТОЛЬКО цифрами
(«присутствовало 18, отсутствовало 2»), без имён. В отличие от самой
переклички (адресована учителю в моменте), дайджест уходит в общий чат
целиком — а разглашать там, кто именно из детей отсутствовал (это может
быть связано с болезнью или семейными обстоятельствами), выходит за рамки
того, на что родитель давал согласие в /add_child: согласие было про
перекличку и общие фото группы, а не про широковещательную рассылку личных
данных конкретного ребёнка всем участникам чата.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class AttendanceCounts:
    present: int
    absent: int
    unmarked: int


@dataclass
class DigestStats:
    stats_date: date
    photos_by_category: dict[str, int]
    duplicates_flagged: int
    homework_posted_today: int
    homework_due_within_24h: int
    attendance: AttendanceCounts | None
    moderation_actions: int

    @property
    def total_photos(self) -> int:
        return sum(self.photos_by_category.values())

    @property
    def has_any_activity(self) -> bool:
        return bool(
            self.total_photos
            or self.homework_posted_today
            or self.homework_due_within_24h
            or self.attendance
            or self.moderation_actions
        )


_CATEGORY_LABELS = {
    "ru": {"food": "еда", "event": "мероприятия", "homework": "ДЗ (фото)", "video_report": "видео-отчёты"},
    "uz": {"food": "ovqat", "event": "tadbirlar", "homework": "uy vazifasi (foto)", "video_report": "video-hisobot"},
    "en": {"food": "food", "event": "events", "homework": "homework (photos)", "video_report": "video reports"},
}

_LABELS = {
    "ru": {
        "title": "Дневной дайджест",
        "photos_received": "Принято фото",
        "duplicate_flagged": "Помечено как дубликат",
        "new_homework": "Новых ДЗ",
        "due_soon": "Дедлайн в ближайшие 24ч",
        "moderation_actions": "Действий модерации",
        "no_activity": "Сегодня активности не зафиксировано.",
    },
    "uz": {
        "title": "Kunlik hisobot",
        "photos_received": "Qabul qilingan fotolar",
        "duplicate_flagged": "Takroriy deb belgilangan",
        "new_homework": "Yangi uy vazifasi",
        "due_soon": "24 soat ichida muddati tugaydi",
        "moderation_actions": "Moderatsiya harakatlari",
        "no_activity": "Bugun hech qanday faoliyat qayd etilmadi.",
    },
    "en": {
        "title": "Daily digest",
        "photos_received": "Photos received",
        "duplicate_flagged": "Flagged as duplicate",
        "new_homework": "New homework",
        "due_soon": "Due within 24h",
        "moderation_actions": "Moderation actions",
        "no_activity": "No activity recorded today.",
    },
}


def format_digest_text(stats: DigestStats, language: str) -> str:
    cat_labels = _CATEGORY_LABELS.get(language, _CATEGORY_LABELS["ru"])
    labels = _LABELS.get(language, _LABELS["ru"])
    date_str = stats.stats_date.strftime("%d.%m.%Y")

    lines = [f"🗞 {labels['title']} — {date_str}"]

    if stats.total_photos:
        by_cat = ", ".join(f"{cat_labels.get(k, k)}: {v}" for k, v in stats.photos_by_category.items() if v)
        lines.append(f"📷 {labels['photos_received']}: {stats.total_photos} ({by_cat})")
        if stats.duplicates_flagged:
            lines.append(f"⚠️ {labels['duplicate_flagged']}: {stats.duplicates_flagged}")

    if stats.homework_posted_today:
        lines.append(f"📚 {labels['new_homework']}: {stats.homework_posted_today}")

    if stats.homework_due_within_24h:
        lines.append(f"⏰ {labels['due_soon']}: {stats.homework_due_within_24h}")

    if stats.attendance:
        a = stats.attendance
        if language == "uz":
            lines.append(f"📋 Yo'qlama: bor {a.present}, yo'q {a.absent}, belgilanmagan {a.unmarked}")
        elif language == "en":
            lines.append(f"📋 Attendance: present {a.present}, absent {a.absent}, unmarked {a.unmarked}")
        else:
            lines.append(f"📋 Перекличка: присутствовало {a.present}, отсутствовало {a.absent}, не отмечено {a.unmarked}")

    if stats.moderation_actions:
        lines.append(f"🛡 {labels['moderation_actions']}: {stats.moderation_actions}")

    if not stats.has_any_activity:
        lines.append(labels["no_activity"])

    return "\n".join(lines)
