from __future__ import annotations

import unittest
from datetime import timedelta

from app.modules.mod_actions.formatting import format_warnings_summary
from app.modules.mod_actions.parsing import MAX_MUTE_DURATION, parse_duration
from app.modules.mod_actions.permissions import can_moderate, is_moderator_role, should_auto_mute


class IsModeratorRoleTests(unittest.TestCase):
    def test_owner_is_moderator(self) -> None:
        self.assertTrue(is_moderator_role("owner"))

    def test_admin_is_moderator(self) -> None:
        self.assertTrue(is_moderator_role("admin"))

    def test_teacher_is_not_moderator(self) -> None:
        """Осознанное решение: TEACHER публикует контент, но не дисциплинирует
        (см. docstring permissions.py)."""
        self.assertFalse(is_moderator_role("teacher"))

    def test_parent_and_student_are_not_moderators(self) -> None:
        self.assertFalse(is_moderator_role("parent"))
        self.assertFalse(is_moderator_role("student"))

    def test_none_is_not_moderator(self) -> None:
        self.assertFalse(is_moderator_role(None))


class CanModerateTests(unittest.TestCase):
    def test_owner_can_moderate_admin(self) -> None:
        self.assertTrue(can_moderate("owner", "admin"))

    def test_owner_can_moderate_teacher_parent_student(self) -> None:
        self.assertTrue(can_moderate("owner", "teacher"))
        self.assertTrue(can_moderate("owner", "parent"))
        self.assertTrue(can_moderate("owner", "student"))

    def test_admin_can_moderate_teacher(self) -> None:
        self.assertTrue(can_moderate("admin", "teacher"))

    def test_admin_cannot_moderate_another_admin(self) -> None:
        """Дыра привилегий, которую обязаны закрывать все серьёзные боты —
        см. docstring can_moderate."""
        self.assertFalse(can_moderate("admin", "admin"))

    def test_admin_cannot_moderate_owner(self) -> None:
        self.assertFalse(can_moderate("admin", "owner"))

    def test_owner_cannot_moderate_another_owner(self) -> None:
        """Строгое неравенство рангов — на практике владелец в группе один,
        но правило должно быть верным само по себе, а не полагаться на это."""
        self.assertFalse(can_moderate("owner", "owner"))

    def test_target_none_is_always_moderatable(self) -> None:
        """Участник без явной роли (обычный родитель/студент, никогда не
        проходивший /promote) — ниже любой настоящей роли."""
        self.assertTrue(can_moderate("admin", None))
        self.assertTrue(can_moderate("owner", None))


class ShouldAutoMuteTests(unittest.TestCase):
    def test_below_threshold_no_mute(self) -> None:
        self.assertFalse(should_auto_mute(1, threshold=3))
        self.assertFalse(should_auto_mute(2, threshold=3))

    def test_exactly_threshold_mutes(self) -> None:
        self.assertTrue(should_auto_mute(3, threshold=3))

    def test_above_threshold_does_not_remute(self) -> None:
        """Срабатывает только на ПЕРВОМ достижении порога — дальше решение за
        человеком-модератором (см. docstring should_auto_mute)."""
        self.assertFalse(should_auto_mute(4, threshold=3))
        self.assertFalse(should_auto_mute(6, threshold=3))

    def test_default_threshold_is_three(self) -> None:
        self.assertTrue(should_auto_mute(3))


class ParseDurationTests(unittest.TestCase):
    def test_minutes(self) -> None:
        self.assertEqual(parse_duration("30m"), timedelta(minutes=30))

    def test_hours(self) -> None:
        self.assertEqual(parse_duration("2h"), timedelta(hours=2))

    def test_days(self) -> None:
        self.assertEqual(parse_duration("1d"), timedelta(days=1))

    def test_case_and_whitespace_insensitive(self) -> None:
        self.assertEqual(parse_duration("  2H  "), timedelta(hours=2))

    def test_empty_string_returns_none(self) -> None:
        self.assertIsNone(parse_duration(""))

    def test_unknown_unit_returns_none(self) -> None:
        self.assertIsNone(parse_duration("5x"))

    def test_non_numeric_amount_returns_none(self) -> None:
        self.assertIsNone(parse_duration("abch"))

    def test_zero_returns_none(self) -> None:
        self.assertIsNone(parse_duration("0h"))

    def test_negative_returns_none(self) -> None:
        self.assertIsNone(parse_duration("-5h"))

    def test_huge_value_clamped_to_max(self) -> None:
        self.assertEqual(parse_duration("1000d"), MAX_MUTE_DURATION)


class FormatWarningsSummaryPluralizationTests(unittest.TestCase):
    """Русское склонение по числу — см. docstring _pluralize_ru."""

    def test_one_warning(self) -> None:
        self.assertIn("1 предупреждение.", format_warnings_summary("Аня", 1, "ru"))

    def test_two_warnings(self) -> None:
        self.assertIn("2 предупреждения.", format_warnings_summary("Аня", 2, "ru"))

    def test_five_warnings(self) -> None:
        self.assertIn("5 предупреждений.", format_warnings_summary("Аня", 5, "ru"))

    def test_eleven_warnings_is_exception(self) -> None:
        """11 — исключение из правила '1 в конце -> ед. число': корректно
        'предупреждений', а не 'предупреждение'."""
        self.assertIn("11 предупреждений.", format_warnings_summary("Аня", 11, "ru"))

    def test_twenty_one_warnings(self) -> None:
        self.assertIn("21 предупреждение.", format_warnings_summary("Аня", 21, "ru"))

    def test_zero_warnings_has_no_count(self) -> None:
        self.assertIn("нет", format_warnings_summary("Аня", 0, "ru"))


if __name__ == "__main__":
    unittest.main()
