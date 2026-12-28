from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from app.modules import MODULE_REGISTRY, get_module
from app.modules.subscriptions.logic import compute_new_expiry, days_remaining
from app.modules.subscriptions.parsing import parse_grant_days


class DaysRemainingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 9, 27, 10, 0, tzinfo=timezone.utc)

    def test_exactly_one_day_left(self) -> None:
        self.assertEqual(days_remaining(self.now + timedelta(days=1), self.now), 1)

    def test_rounds_up_partial_day(self) -> None:
        """30 часов до истечения — это "1 день", а не "0": иначе /subscribe
        показывал бы "0 дней осталось" ещё до полуночи последнего дня,
        хотя подписка формально ещё активна."""
        self.assertEqual(days_remaining(self.now + timedelta(hours=30), self.now), 2)

    def test_less_than_a_day_still_rounds_up_to_one(self) -> None:
        self.assertEqual(days_remaining(self.now + timedelta(hours=1), self.now), 1)

    def test_already_expired_returns_zero_not_negative(self) -> None:
        self.assertEqual(days_remaining(self.now - timedelta(days=5), self.now), 0)

    def test_expires_exactly_now_returns_zero(self) -> None:
        self.assertEqual(days_remaining(self.now, self.now), 0)


class ComputeNewExpiryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 9, 27, 10, 0, tzinfo=timezone.utc)

    def test_no_existing_subscription_counts_from_now(self) -> None:
        result = compute_new_expiry(None, 30, self.now)
        self.assertEqual(result, self.now + timedelta(days=30))

    def test_expired_subscription_counts_from_now_not_from_old_expiry(self) -> None:
        old_expiry = self.now - timedelta(days=100)  # истекла давно
        result = compute_new_expiry(old_expiry, 30, self.now)
        self.assertEqual(result, self.now + timedelta(days=30))

    def test_still_active_subscription_extends_from_its_own_expiry(self) -> None:
        """Ключевой сценарий: повторный /grant_subscription на ещё активную
        подписку должен ПРИБАВЛЯТЬ дни сверху, а не обнулять уже
        оплаченный остаток, посчитав от now."""
        future_expiry = self.now + timedelta(days=10)
        result = compute_new_expiry(future_expiry, 30, self.now)
        self.assertEqual(result, future_expiry + timedelta(days=30))

    def test_expires_exactly_now_counts_from_now_not_from_itself(self) -> None:
        result = compute_new_expiry(self.now, 30, self.now)
        self.assertEqual(result, self.now + timedelta(days=30))


class ParseGrantDaysTests(unittest.TestCase):
    def test_valid_positive_integer(self) -> None:
        self.assertEqual(parse_grant_days("30"), 30)

    def test_strips_surrounding_whitespace(self) -> None:
        self.assertEqual(parse_grant_days("  30  "), 30)

    def test_zero_is_rejected(self) -> None:
        self.assertIsNone(parse_grant_days("0"))

    def test_negative_is_rejected(self) -> None:
        self.assertIsNone(parse_grant_days("-5"))

    def test_non_numeric_is_rejected(self) -> None:
        self.assertIsNone(parse_grant_days("тридцать"))

    def test_empty_string_is_rejected(self) -> None:
        self.assertIsNone(parse_grant_days(""))

    def test_decimal_is_rejected(self) -> None:
        self.assertIsNone(parse_grant_days("30.5"))

    def test_absurdly_large_value_is_rejected(self) -> None:
        """Защита от опечатки (лишний ноль) — не молча принимаем что попало."""
        self.assertIsNone(parse_grant_days("300000"))

    def test_ten_years_is_accepted(self) -> None:
        self.assertEqual(parse_grant_days("3650"), 3650)


class ModuleRegistryPremiumTests(unittest.TestCase):
    def test_only_face_search_is_premium(self) -> None:
        """Граница платного/бесплатного — бизнес-решение Темурбека (см.
        docs/ROADMAP.md, Фаза 3): перевод любого другого модуля в premium
        меняет то, что уже работало бесплатно, поэтому должен быть явным
        решением, а не случайной правкой реестра — этот тест упадёт и
        заставит заметить."""
        premium_keys = {m.key for m in MODULE_REGISTRY if m.premium}
        self.assertEqual(premium_keys, {"face_search"})

    def test_every_module_has_display_name_in_all_locales(self) -> None:
        import json

        from app.i18n.translator import LOCALES_DIR

        for path in LOCALES_DIR.glob("*.json"):
            keys = set(json.loads(path.read_text(encoding="utf-8")))
            for module in MODULE_REGISTRY:
                self.assertIn(module.name_i18n_key, keys, f"{module.key} нет в {path.name}")

    def test_all_subscription_message_keys_exist_in_all_locales(self) -> None:
        import json

        from app.i18n.translator import LOCALES_DIR

        required = {
            "subscription.status_active",
            "subscription.status_inactive",
            "subscription.premium_locked",
            "subscription.grant_not_superadmin",
            "subscription.grant_usage",
            "subscription.grant_success",
            "subscription.expired_notice",
        }
        for path in LOCALES_DIR.glob("*.json"):
            keys = set(json.loads(path.read_text(encoding="utf-8")))
            self.assertFalse(required - keys, f"{path.name}: нет {required - keys}")

    def test_get_module_returns_none_for_unknown_key(self) -> None:
        self.assertIsNone(get_module("does_not_exist"))


if __name__ == "__main__":
    unittest.main()
