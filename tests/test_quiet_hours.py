from __future__ import annotations

import unittest
from datetime import time

from app.modules.quiet_hours.formatting import (
    format_invalid_quiet_hours,
    format_module_disabled,
    format_only_owner,
    format_quiet_hours_deleted_notice,
    format_quiet_hours_set,
)
from app.modules.quiet_hours.logic import is_exempt, is_within_quiet_hours
from app.modules.quiet_hours.parsing import parse_quiet_hours_args


class IsWithinQuietHoursTests(unittest.TestCase):
    def test_wraparound_range_inside_late_night(self) -> None:
        self.assertTrue(is_within_quiet_hours(time(23, 30), time(22, 0), time(7, 0)))

    def test_wraparound_range_inside_early_morning(self) -> None:
        self.assertTrue(is_within_quiet_hours(time(6, 0), time(22, 0), time(7, 0)))

    def test_wraparound_range_outside_during_day(self) -> None:
        self.assertFalse(is_within_quiet_hours(time(14, 0), time(22, 0), time(7, 0)))

    def test_wraparound_boundary_start_inclusive(self) -> None:
        self.assertTrue(is_within_quiet_hours(time(22, 0), time(22, 0), time(7, 0)))

    def test_wraparound_boundary_end_exclusive(self) -> None:
        self.assertFalse(is_within_quiet_hours(time(7, 0), time(22, 0), time(7, 0)))

    def test_normal_range_inside(self) -> None:
        """Например, дневной тихий час детсада 13:00-15:00 — не переходит
        через полночь."""
        self.assertTrue(is_within_quiet_hours(time(14, 0), time(13, 0), time(15, 0)))

    def test_normal_range_outside(self) -> None:
        self.assertFalse(is_within_quiet_hours(time(20, 0), time(13, 0), time(15, 0)))

    def test_equal_start_and_end_means_all_day(self) -> None:
        self.assertTrue(is_within_quiet_hours(time(3, 0), time(0, 0), time(0, 0)))
        self.assertTrue(is_within_quiet_hours(time(23, 59), time(0, 0), time(0, 0)))


class IsExemptTests(unittest.TestCase):
    def test_owner_exempt(self) -> None:
        self.assertTrue(is_exempt("owner"))

    def test_admin_exempt(self) -> None:
        self.assertTrue(is_exempt("admin"))

    def test_teacher_exempt(self) -> None:
        """Шире, чем mod_actions.MODERATOR_ROLES — учитель может писать
        срочное объявление в любое время, не будучи модератором в смысле
        warn/mute/ban."""
        self.assertTrue(is_exempt("teacher"))

    def test_parent_not_exempt(self) -> None:
        self.assertFalse(is_exempt("parent"))

    def test_student_not_exempt(self) -> None:
        self.assertFalse(is_exempt("student"))

    def test_none_not_exempt(self) -> None:
        self.assertFalse(is_exempt(None))


class ParseQuietHoursArgsTests(unittest.TestCase):
    def test_valid_range(self) -> None:
        result = parse_quiet_hours_args("22:00 07:00")
        self.assertIsNotNone(result)
        self.assertEqual(result.start, time(22, 0))
        self.assertEqual(result.end, time(7, 0))

    def test_single_digit_hour_rejected_needs_leading_zero_format(self) -> None:
        """22:5 — минуты без ведущего нуля тоже должны разбираться
        (int('5') == 5), а не считаться ошибкой."""
        result = parse_quiet_hours_args("22:5 7:0")
        self.assertIsNotNone(result)
        self.assertEqual(result.start, time(22, 5))
        self.assertEqual(result.end, time(7, 0))

    def test_missing_second_time_returns_none(self) -> None:
        self.assertIsNone(parse_quiet_hours_args("22:00"))

    def test_out_of_range_hour_returns_none(self) -> None:
        self.assertIsNone(parse_quiet_hours_args("25:00 07:00"))

    def test_out_of_range_minute_returns_none(self) -> None:
        self.assertIsNone(parse_quiet_hours_args("22:75 07:00"))

    def test_non_numeric_returns_none(self) -> None:
        self.assertIsNone(parse_quiet_hours_args("вечер утро"))

    def test_missing_colon_returns_none(self) -> None:
        self.assertIsNone(parse_quiet_hours_args("2200 0700"))

    def test_empty_string_returns_none(self) -> None:
        self.assertIsNone(parse_quiet_hours_args(""))


class QuietHoursFormattingTests(unittest.TestCase):
    def test_set_ru_formats_both_times_hh_mm(self) -> None:
        result = format_quiet_hours_set(time(22, 0), time(7, 5), "ru")
        self.assertIn("22:00", result)
        self.assertIn("07:05", result)

    def test_set_uz(self) -> None:
        result = format_quiet_hours_set(time(22, 0), time(7, 0), "uz")
        self.assertIn("22:00", result)
        self.assertIn("07:00", result)

    def test_deleted_notice_mentions_end_time_ru(self) -> None:
        result = format_quiet_hours_deleted_notice(time(7, 0), "ru")
        self.assertIn("07:00", result)

    def test_deleted_notice_mentions_end_time_uz(self) -> None:
        result = format_quiet_hours_deleted_notice(time(7, 0), "uz")
        self.assertIn("07:00", result)

    def test_invalid_quiet_hours_shows_command_example_both_languages(self) -> None:
        self.assertIn("/quiet_hours", format_invalid_quiet_hours("ru"))
        self.assertIn("/quiet_hours", format_invalid_quiet_hours("uz"))

    def test_only_owner_ru(self) -> None:
        self.assertIn("владелец", format_only_owner("ru"))

    def test_module_disabled_mentions_settings_both_languages(self) -> None:
        self.assertIn("/settings", format_module_disabled("ru"))
        self.assertIn("/settings", format_module_disabled("uz"))


if __name__ == "__main__":
    unittest.main()
