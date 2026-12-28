from __future__ import annotations

import unittest

from app.modules.nsfw_filter.logic import DEFAULT_THRESHOLD, should_flag


class ShouldFlagTests(unittest.TestCase):
    def test_low_score_not_flagged(self) -> None:
        self.assertFalse(should_flag(0.1))

    def test_score_below_default_threshold_not_flagged(self) -> None:
        self.assertFalse(should_flag(0.79))

    def test_score_at_default_threshold_is_flagged(self) -> None:
        self.assertTrue(should_flag(0.8))

    def test_high_score_flagged(self) -> None:
        self.assertTrue(should_flag(0.99))

    def test_custom_threshold_overrides_default(self) -> None:
        self.assertTrue(should_flag(0.5, threshold=0.4))
        self.assertFalse(should_flag(0.5, threshold=0.6))

    def test_default_threshold_constant_is_conservative(self) -> None:
        """0.8, не 0.5 — сознательно консервативно в сторону меньшего числа
        ложных срабатываний, см. docstring logic.py."""
        self.assertGreaterEqual(DEFAULT_THRESHOLD, 0.7)


if __name__ == "__main__":
    unittest.main()
