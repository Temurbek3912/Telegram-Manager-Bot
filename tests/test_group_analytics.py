from __future__ import annotations

import unittest

from app.modules.group_analytics.formatting import (
    format_analytics_summary,
    format_module_disabled,
    format_no_data,
    format_only_moderators,
)
from app.modules.group_analytics.logic import (
    classify_membership_transition,
    net_membership_change,
    rank_top_active,
    total_and_average,
)


class NetMembershipChangeTests(unittest.TestCase):
    def test_only_joins(self) -> None:
        self.assertEqual(net_membership_change(["join", "join", "join"]), 3)

    def test_only_leaves(self) -> None:
        self.assertEqual(net_membership_change(["leave", "leave"]), -2)

    def test_mixed(self) -> None:
        self.assertEqual(net_membership_change(["join", "join", "leave", "join", "leave"]), 1)

    def test_empty_list(self) -> None:
        self.assertEqual(net_membership_change([]), 0)

    def test_unknown_event_type_ignored(self) -> None:
        """Не должно падать на неожиданном значении — считаем только
        известные типы, остальное молча пропускаем."""
        self.assertEqual(net_membership_change(["join", "banned", "join"]), 2)


class RankTopActiveTests(unittest.TestCase):
    def test_sorts_descending(self) -> None:
        counts = {"Аня": 5, "Боря": 20, "Вера": 10}
        result = rank_top_active(counts, limit=5)
        self.assertEqual(result, [("Боря", 20), ("Вера", 10), ("Аня", 5)])

    def test_respects_limit(self) -> None:
        counts = {"A": 1, "B": 2, "C": 3, "D": 4}
        result = rank_top_active(counts, limit=2)
        self.assertEqual(len(result), 2)
        self.assertEqual(result, [("D", 4), ("C", 3)])

    def test_empty_counts(self) -> None:
        self.assertEqual(rank_top_active({}, limit=5), [])

    def test_default_limit_is_five(self) -> None:
        counts = {str(i): i for i in range(10)}
        self.assertEqual(len(rank_top_active(counts)), 5)


class TotalAndAverageTests(unittest.TestCase):
    def test_basic_average(self) -> None:
        total, average = total_and_average([10, 20, 30])
        self.assertEqual(total, 60)
        self.assertAlmostEqual(average, 20.0)

    def test_empty_list_returns_zeros_not_error(self) -> None:
        total, average = total_and_average([])
        self.assertEqual(total, 0)
        self.assertEqual(average, 0.0)

    def test_single_day(self) -> None:
        total, average = total_and_average([42])
        self.assertEqual(total, 42)
        self.assertAlmostEqual(average, 42.0)


class ClassifyMembershipTransitionTests(unittest.TestCase):
    def test_left_to_member_is_join(self) -> None:
        self.assertEqual(classify_membership_transition("left", "member"), "join")

    def test_kicked_to_member_is_join(self) -> None:
        self.assertEqual(classify_membership_transition("kicked", "member"), "join")

    def test_left_directly_to_administrator_is_still_join(self) -> None:
        """Добавили сразу администратором, минуя member — всё равно вход,
        не роль поменялась у уже присутствующего (см. docstring про то,
        чем это шире фильтра капчи)."""
        self.assertEqual(classify_membership_transition("left", "administrator"), "join")

    def test_member_to_left_is_leave(self) -> None:
        self.assertEqual(classify_membership_transition("member", "left"), "leave")

    def test_administrator_to_kicked_is_leave(self) -> None:
        self.assertEqual(classify_membership_transition("administrator", "kicked"), "leave")

    def test_member_to_administrator_is_not_a_transition(self) -> None:
        """Повышение роли у уже присутствующего участника — не вход и не
        выход."""
        self.assertIsNone(classify_membership_transition("member", "administrator"))

    def test_left_to_kicked_is_not_a_transition(self) -> None:
        """Оба статуса — "не в группе", переход между ними не пересекает
        границу."""
        self.assertIsNone(classify_membership_transition("left", "kicked"))

    def test_restricted_counts_as_present(self) -> None:
        self.assertIsNone(classify_membership_transition("member", "restricted"))
        self.assertEqual(classify_membership_transition("kicked", "restricted"), "join")


class FormatAnalyticsSummaryTests(unittest.TestCase):
    def test_positive_net_change_gets_explicit_plus_sign_ru(self) -> None:
        result = format_analytics_summary(
            current_members=50, net_change=5, period_days=7,
            total_messages=100, average_per_day=14.3, top_active=[], language="ru",
        )
        self.assertIn("(+5 за период)", result)

    def test_zero_net_change_also_gets_plus_sign(self) -> None:
        """net_change сам по себе не несёт минус при 0 — плюс должен
        добавляться и здесь, а не только для строго положительных."""
        result = format_analytics_summary(
            current_members=50, net_change=0, period_days=7,
            total_messages=100, average_per_day=14.3, top_active=[], language="ru",
        )
        self.assertIn("(+0 за период)", result)

    def test_negative_net_change_uses_its_own_minus_not_doubled(self) -> None:
        """net_change=-3 форматируется в строку как '-3' самим Python — если
        бы код всё равно добавлял '+', получилось бы неверное '+-3'."""
        result = format_analytics_summary(
            current_members=50, net_change=-3, period_days=7,
            total_messages=100, average_per_day=14.3, top_active=[], language="ru",
        )
        self.assertIn("(-3 за период)", result)
        self.assertNotIn("+-3", result)

    def test_average_rounded_to_one_decimal(self) -> None:
        result = format_analytics_summary(
            current_members=50, net_change=0, period_days=7,
            total_messages=100, average_per_day=14.2857, top_active=[], language="ru",
        )
        self.assertIn("14.3", result)

    def test_top_active_section_omitted_when_empty(self) -> None:
        result = format_analytics_summary(
            current_members=50, net_change=0, period_days=7,
            total_messages=0, average_per_day=0.0, top_active=[], language="ru",
        )
        self.assertNotIn("Самые активные", result)

    def test_top_active_section_lists_names_ranked(self) -> None:
        result = format_analytics_summary(
            current_members=50, net_change=0, period_days=7,
            total_messages=30, average_per_day=4.3,
            top_active=[("Аня", 20), ("Боря", 10)], language="ru",
        )
        self.assertIn("1. Аня — 20", result)
        self.assertIn("2. Боря — 10", result)

    def test_uz_language_branch(self) -> None:
        result = format_analytics_summary(
            current_members=50, net_change=2, period_days=7,
            total_messages=30, average_per_day=4.3, top_active=[], language="uz",
        )
        self.assertIn("Guruh statistikasi", result)
        self.assertIn("(+2", result)


class GroupAnalyticsMiscFormattingTests(unittest.TestCase):
    def test_no_data_mentions_period_ru(self) -> None:
        self.assertIn("7", format_no_data(7, "ru"))

    def test_no_data_uz(self) -> None:
        self.assertIn("7", format_no_data(7, "uz"))

    def test_module_disabled_mentions_settings_both_languages(self) -> None:
        self.assertIn("/settings", format_module_disabled("ru"))
        self.assertIn("/settings", format_module_disabled("uz"))

    def test_only_moderators_ru(self) -> None:
        self.assertIn("владельцу", format_only_moderators("ru"))


if __name__ == "__main__":
    unittest.main()
