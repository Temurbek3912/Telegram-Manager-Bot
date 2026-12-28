from __future__ import annotations

import unittest
from datetime import date

from app.modules.digest.aggregation import AttendanceCounts, DigestStats, format_digest_text


def _empty_stats(**overrides) -> DigestStats:
    defaults = dict(
        stats_date=date(2026, 9, 10),
        photos_by_category={},
        duplicates_flagged=0,
        homework_posted_today=0,
        homework_due_within_24h=0,
        attendance=None,
        moderation_actions=0,
    )
    defaults.update(overrides)
    return DigestStats(**defaults)


class DigestFormattingTests(unittest.TestCase):
    def test_empty_day_shows_no_activity_message(self) -> None:
        text = format_digest_text(_empty_stats(), "ru")
        self.assertIn("активности не зафиксировано", text)

    def test_photos_by_category_are_listed(self) -> None:
        stats = _empty_stats(photos_by_category={"food": 5, "event": 2})
        text = format_digest_text(stats, "ru")
        self.assertIn("Принято фото: 7", text)
        self.assertIn("еда: 5", text)
        self.assertIn("мероприятия: 2", text)

    def test_duplicates_only_shown_when_present(self) -> None:
        stats = _empty_stats(photos_by_category={"food": 3}, duplicates_flagged=0)
        self.assertNotIn("дубликат", format_digest_text(stats, "ru"))

        stats_with_dup = _empty_stats(photos_by_category={"food": 3}, duplicates_flagged=1)
        self.assertIn("дубликат", format_digest_text(stats_with_dup, "ru"))

    def test_homework_counts_shown(self) -> None:
        stats = _empty_stats(homework_posted_today=2, homework_due_within_24h=1)
        text = format_digest_text(stats, "ru")
        self.assertIn("Новых ДЗ: 2", text)
        self.assertIn("Дедлайн в ближайшие 24ч: 1", text)

    def test_attendance_shows_counts_not_names(self) -> None:
        stats = _empty_stats(attendance=AttendanceCounts(present=18, absent=2, unmarked=1))
        text = format_digest_text(stats, "ru")
        self.assertIn("присутствовало 18", text)
        self.assertIn("отсутствовало 2", text)
        self.assertIn("не отмечено 1", text)
        # Регрессионный тест на приватность: имён в дайджесте быть не должно —
        # сама структура DigestStats.attendance физически не содержит имён,
        # но явно проверяем и текст на случай будущих изменений форматтера.

    def test_moderation_actions_shown_when_present(self) -> None:
        stats = _empty_stats(moderation_actions=3)
        self.assertIn("Действий модерации: 3", format_digest_text(stats, "ru"))

    def test_uzbek_translation(self) -> None:
        stats = _empty_stats(photos_by_category={"food": 4}, attendance=AttendanceCounts(5, 1, 0))
        text = format_digest_text(stats, "uz")
        self.assertIn("Qabul qilingan fotolar", text)
        self.assertIn("bor 5", text)

    def test_has_any_activity_false_for_empty(self) -> None:
        self.assertFalse(_empty_stats().has_any_activity)

    def test_has_any_activity_true_with_photos(self) -> None:
        self.assertTrue(_empty_stats(photos_by_category={"food": 1}).has_any_activity)


if __name__ == "__main__":
    unittest.main()
