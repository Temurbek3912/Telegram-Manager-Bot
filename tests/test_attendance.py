from __future__ import annotations

import unittest

from app.modules.attendance.state import (
    AttendanceStatus,
    build_summary,
    format_summary_text,
    next_status,
    status_icon,
)


class NextStatusTests(unittest.TestCase):
    def test_unmarked_becomes_present(self) -> None:
        self.assertEqual(next_status(AttendanceStatus.UNMARKED), AttendanceStatus.PRESENT)

    def test_present_becomes_absent(self) -> None:
        self.assertEqual(next_status(AttendanceStatus.PRESENT), AttendanceStatus.ABSENT)

    def test_absent_becomes_present(self) -> None:
        self.assertEqual(next_status(AttendanceStatus.ABSENT), AttendanceStatus.PRESENT)

    def test_full_cycle_never_returns_to_unmarked(self) -> None:
        status = AttendanceStatus.UNMARKED
        seen = set()
        for _ in range(6):
            status = next_status(status)
            seen.add(status)
        self.assertNotIn(AttendanceStatus.UNMARKED, seen)


class StatusIconTests(unittest.TestCase):
    def test_icons_are_distinct(self) -> None:
        icons = {status_icon(s) for s in AttendanceStatus}
        self.assertEqual(len(icons), 3)


class BuildSummaryTests(unittest.TestCase):
    def test_splits_by_status(self) -> None:
        records = [
            ("Азиз", AttendanceStatus.PRESENT),
            ("Малика", AttendanceStatus.ABSENT),
            ("Ким", AttendanceStatus.UNMARKED),
        ]
        summary = build_summary(records)
        self.assertEqual(summary.present, ["Азиз"])
        self.assertEqual(summary.absent, ["Малика"])
        self.assertEqual(summary.unmarked, ["Ким"])
        self.assertEqual(summary.total, 3)

    def test_empty_records(self) -> None:
        summary = build_summary([])
        self.assertEqual(summary.total, 0)


class FormatSummaryTests(unittest.TestCase):
    def test_russian_includes_names(self) -> None:
        summary = build_summary([("Азиз", AttendanceStatus.PRESENT), ("Малика", AttendanceStatus.ABSENT)])
        text = format_summary_text(summary, "ru")
        self.assertIn("Азиз", text)
        self.assertIn("Малика", text)
        self.assertIn("Присутствуют: 1", text)
        self.assertIn("Отсутствуют: 1", text)

    def test_uzbek_translation(self) -> None:
        summary = build_summary([("Aziz", AttendanceStatus.PRESENT)])
        text = format_summary_text(summary, "uz")
        self.assertIn("Bor: 1", text)

    def test_unmarked_omitted_when_empty(self) -> None:
        summary = build_summary([("Азиз", AttendanceStatus.PRESENT)])
        text = format_summary_text(summary, "ru")
        self.assertNotIn("Не отмечены", text)

    def test_unmarked_shown_when_present(self) -> None:
        summary = build_summary([("Ким", AttendanceStatus.UNMARKED)])
        text = format_summary_text(summary, "ru")
        self.assertIn("Не отмечены", text)
        self.assertIn("Ким", text)


if __name__ == "__main__":
    unittest.main()
