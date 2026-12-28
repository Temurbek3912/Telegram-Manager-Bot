from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from app.modules.homework.formatting import format_homework_post, format_reminder_message
from app.modules.homework.parsing import TASHKENT_TZ, parse_homework_args
from app.modules.homework.reminders import ReminderState, due_reminders


class DueRemindersTests(unittest.TestCase):
    def test_no_reminders_far_from_deadline(self) -> None:
        deadline = datetime.now(timezone.utc) + timedelta(days=3)
        self.assertEqual(due_reminders(deadline, datetime.now(timezone.utc), ReminderState()), [])

    def test_24h_window_triggers(self) -> None:
        now = datetime.now(timezone.utc)
        deadline = now + timedelta(hours=20)
        self.assertEqual(due_reminders(deadline, now, ReminderState()), ["24h"])

    def test_already_sent_reminder_not_repeated(self) -> None:
        now = datetime.now(timezone.utc)
        deadline = now + timedelta(hours=20)
        state = ReminderState(sent_24h=True)
        self.assertEqual(due_reminders(deadline, now, state), [])

    def test_deadline_passed_returns_nothing(self) -> None:
        now = datetime.now(timezone.utc)
        deadline = now - timedelta(minutes=5)
        self.assertEqual(due_reminders(deadline, now, ReminderState()), [])

    def test_catches_up_multiple_windows_after_downtime(self) -> None:
        """Бот не запускался долго, и дедлайн уже в пределах 2 часов —
        должны сразу сработать и 24h-, и 3h-окно (оба ещё не отправлены),
        но не 1h (время до дедлайна больше часа)."""
        now = datetime.now(timezone.utc)
        deadline = now + timedelta(hours=2)
        self.assertEqual(due_reminders(deadline, now, ReminderState()), ["24h", "3h"])

    def test_exactly_at_window_boundary_triggers(self) -> None:
        now = datetime.now(timezone.utc)
        deadline = now + timedelta(hours=1)  # ровно граница
        self.assertIn("1h", due_reminders(deadline, now, ReminderState()))


class ParseHomeworkArgsTests(unittest.TestCase):
    def test_parses_title_and_deadline_only(self) -> None:
        result = parse_homework_args("Прочитать главу 3 | 10.09.2026 18:00")
        self.assertIsNotNone(result)
        self.assertEqual(result.title, "Прочитать главу 3")
        self.assertIsNone(result.description)
        self.assertEqual(result.deadline, datetime(2026, 9, 10, 18, 0, tzinfo=TASHKENT_TZ))

    def test_parses_title_description_and_deadline(self) -> None:
        result = parse_homework_args("Эссе | Про осень, 200 слов | 15.09.2026 09:00")
        self.assertEqual(result.title, "Эссе")
        self.assertEqual(result.description, "Про осень, 200 слов")

    def test_invalid_date_format_returns_none(self) -> None:
        self.assertIsNone(parse_homework_args("Задание | 2026-09-10 18:00"))

    def test_missing_pipe_returns_none(self) -> None:
        self.assertIsNone(parse_homework_args("Просто текст без разделителя"))

    def test_empty_title_returns_none(self) -> None:
        self.assertIsNone(parse_homework_args(" | 10.09.2026 18:00"))

    def test_too_many_parts_returns_none(self) -> None:
        self.assertIsNone(parse_homework_args("a | b | c | 10.09.2026 18:00"))


class FormattingTests(unittest.TestCase):
    def test_format_homework_post_includes_hashtag(self) -> None:
        deadline = datetime(2026, 9, 10, 18, 0, tzinfo=TASHKENT_TZ)
        text = format_homework_post("Прочитать главу 3", None, deadline, "ru")
        self.assertIn("#дз", text)
        self.assertIn("Прочитать главу 3", text)
        self.assertIn("10.09.2026 18:00", text)

    def test_format_homework_post_with_description(self) -> None:
        deadline = datetime(2026, 9, 10, 18, 0, tzinfo=TASHKENT_TZ)
        text = format_homework_post("Эссе", "200 слов про осень", deadline, "ru")
        self.assertIn("200 слов про осень", text)

    def test_format_reminder_message_russian(self) -> None:
        deadline = datetime(2026, 9, 10, 18, 0, tzinfo=TASHKENT_TZ)
        text = format_reminder_message("Эссе", deadline, "3h", "ru")
        self.assertIn("через 3 часа", text)
        self.assertIn("Эссе", text)

    def test_format_reminder_message_uzbek(self) -> None:
        deadline = datetime(2026, 9, 10, 18, 0, tzinfo=TASHKENT_TZ)
        text = format_reminder_message("Insho", deadline, "1h", "uz")
        self.assertIn("1 soatdan keyin", text)


if __name__ == "__main__":
    unittest.main()
