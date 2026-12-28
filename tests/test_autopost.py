from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from app.modules.autopost.formatting import (
    ScheduledPostSummary,
    format_cancelled,
    format_confirmation,
    format_scheduled_list,
    truncate_preview,
)
from app.modules.autopost.parsing import TASHKENT_TZ, is_in_past, parse_schedule_args


class ParseScheduleArgsTests(unittest.TestCase):
    def test_parses_date_and_text(self) -> None:
        result = parse_schedule_args("10.09.2026 09:00 | Не забудьте форму")
        self.assertIsNotNone(result)
        self.assertEqual(result.text, "Не забудьте форму")
        self.assertEqual(result.scheduled_at, datetime(2026, 9, 10, 9, 0, tzinfo=TASHKENT_TZ))

    def test_text_may_contain_further_pipes(self) -> None:
        """Только ПЕРВЫЙ '|' — разделитель; остальные — часть текста поста
        (см. docstring parsing.py про причину такого порядка полей)."""
        result = parse_schedule_args("10.09.2026 09:00 | Пункт 1 | Пункт 2 | Пункт 3")
        self.assertIsNotNone(result)
        self.assertEqual(result.text, "Пункт 1 | Пункт 2 | Пункт 3")

    def test_missing_separator_returns_none(self) -> None:
        self.assertIsNone(parse_schedule_args("Просто текст без даты и разделителя"))

    def test_invalid_date_format_returns_none(self) -> None:
        self.assertIsNone(parse_schedule_args("2026-09-10 09:00 | Текст"))

    def test_empty_text_returns_none(self) -> None:
        self.assertIsNone(parse_schedule_args("10.09.2026 09:00 |   "))

    def test_text_over_max_length_returns_none(self) -> None:
        too_long = "a" * 4097
        self.assertIsNone(parse_schedule_args(f"10.09.2026 09:00 | {too_long}"))

    def test_text_at_max_length_is_accepted(self) -> None:
        exactly_max = "a" * 4096
        result = parse_schedule_args(f"10.09.2026 09:00 | {exactly_max}")
        self.assertIsNotNone(result)

    def test_whitespace_around_date_is_trimmed(self) -> None:
        result = parse_schedule_args("  10.09.2026 09:00  |  Текст  ")
        self.assertIsNotNone(result)
        self.assertEqual(result.text, "Текст")


class IsInPastTests(unittest.TestCase):
    def test_future_datetime_is_not_past(self) -> None:
        now = datetime.now(timezone.utc)
        self.assertFalse(is_in_past(now + timedelta(hours=1), now))

    def test_past_datetime_is_past(self) -> None:
        now = datetime.now(timezone.utc)
        self.assertTrue(is_in_past(now - timedelta(minutes=1), now))

    def test_exact_now_counts_as_past(self) -> None:
        """Пограничный случай: планирование ровно "на текущую минуту"
        отклоняется — к моменту, когда пользователь получит ответ бота,
        время уже гарантированно прошло."""
        now = datetime.now(timezone.utc)
        self.assertTrue(is_in_past(now, now))


class TruncatePreviewTests(unittest.TestCase):
    def test_short_text_unchanged(self) -> None:
        self.assertEqual(truncate_preview("Короткий текст"), "Короткий текст")

    def test_long_text_truncated_with_ellipsis(self) -> None:
        text = "a" * 100
        result = truncate_preview(text, max_length=60)
        self.assertEqual(len(result), 60)
        self.assertTrue(result.endswith("…"))

    def test_multiline_text_collapsed_to_single_line(self) -> None:
        result = truncate_preview("Строка один\nСтрока два")
        self.assertNotIn("\n", result)
        self.assertEqual(result, "Строка один Строка два")


class FormatConfirmationTests(unittest.TestCase):
    def test_russian_confirmation_includes_datetime(self) -> None:
        when = datetime(2026, 9, 10, 9, 0, tzinfo=TASHKENT_TZ)
        text = format_confirmation(when, "ru")
        self.assertIn("10.09.2026 09:00", text)

    def test_uzbek_confirmation_includes_datetime(self) -> None:
        when = datetime(2026, 9, 10, 9, 0, tzinfo=TASHKENT_TZ)
        text = format_confirmation(when, "uz")
        self.assertIn("10.09.2026 09:00", text)


class FormatScheduledListTests(unittest.TestCase):
    def test_empty_list_russian(self) -> None:
        self.assertIn("нет", format_scheduled_list([], "ru"))

    def test_empty_list_uzbek(self) -> None:
        self.assertIn("yo'q", format_scheduled_list([], "uz"))

    def test_lists_each_post_with_id_and_date(self) -> None:
        posts = [
            ScheduledPostSummary(id=1, text="Первый пост", scheduled_at=datetime(2026, 9, 10, 9, 0, tzinfo=TASHKENT_TZ)),
            ScheduledPostSummary(id=2, text="Второй пост", scheduled_at=datetime(2026, 9, 11, 10, 0, tzinfo=TASHKENT_TZ)),
        ]
        text = format_scheduled_list(posts, "ru")
        self.assertIn("#1", text)
        self.assertIn("#2", text)
        self.assertIn("Первый пост", text)
        self.assertIn("10.09.2026 09:00", text)

    def test_disabled_module_adds_warning(self) -> None:
        posts = [ScheduledPostSummary(id=1, text="Пост", scheduled_at=datetime(2026, 9, 10, 9, 0, tzinfo=TASHKENT_TZ))]
        text = format_scheduled_list(posts, "ru", module_enabled=False)
        self.assertIn("⚠️", text)
        self.assertIn("НЕ будут отправлены", text)

    def test_enabled_module_has_no_warning(self) -> None:
        posts = [ScheduledPostSummary(id=1, text="Пост", scheduled_at=datetime(2026, 9, 10, 9, 0, tzinfo=TASHKENT_TZ))]
        text = format_scheduled_list(posts, "ru", module_enabled=True)
        self.assertNotIn("⚠️", text)


class FormatCancelledTests(unittest.TestCase):
    def test_russian(self) -> None:
        self.assertIn("#5", format_cancelled(5, "ru"))

    def test_uzbek(self) -> None:
        self.assertIn("#5", format_cancelled(5, "uz"))


if __name__ == "__main__":
    unittest.main()
