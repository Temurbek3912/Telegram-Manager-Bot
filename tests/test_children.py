from __future__ import annotations

import unittest

from app.modules.children.validation import is_valid_child_name


class ChildNameValidationTests(unittest.TestCase):
    def test_normal_name_is_valid(self) -> None:
        self.assertTrue(is_valid_child_name("Азиз Каримов"))

    def test_uzbek_latin_name_is_valid(self) -> None:
        self.assertTrue(is_valid_child_name("Malika Yusupova"))

    def test_too_short_is_invalid(self) -> None:
        self.assertFalse(is_valid_child_name("А"))

    def test_empty_is_invalid(self) -> None:
        self.assertFalse(is_valid_child_name("   "))

    def test_command_like_input_is_invalid(self) -> None:
        self.assertFalse(is_valid_child_name("/settings"))

    def test_digits_only_is_invalid(self) -> None:
        self.assertFalse(is_valid_child_name("12345"))

    def test_too_long_is_invalid(self) -> None:
        self.assertFalse(is_valid_child_name("А" * 101))

    def test_strips_surrounding_whitespace_before_checking_length(self) -> None:
        self.assertTrue(is_valid_child_name("  Ким  "))


if __name__ == "__main__":
    unittest.main()
