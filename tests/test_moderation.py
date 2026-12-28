from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from app.modules.moderation.captcha import generate_math_captcha
from app.modules.moderation.profanity_filter import ProfanityVerdict, _normalize_token, check_text
from app.modules.moderation.spam_filter import contains_invite_link, count_links, evaluate_message, is_flooding


class SpamFilterTests(unittest.TestCase):
    def test_count_links_various_formats(self) -> None:
        text = "Смотрите https://example.com и www.spam.uz и t.me/somechannel"
        self.assertEqual(count_links(text), 3)

    def test_no_links_in_normal_text(self) -> None:
        self.assertEqual(count_links("Завтра линейка в 9 утра"), 0)

    def test_contains_invite_link_detects_joinchat(self) -> None:
        self.assertTrue(contains_invite_link("Заходите t.me/joinchat/AAAABBBCCC"))
        self.assertTrue(contains_invite_link("t.me/+AbCdEfGhIj"))

    def test_contains_invite_link_false_for_normal_link(self) -> None:
        self.assertFalse(contains_invite_link("Наш сайт: https://school5.uz"))

    def test_is_flooding_below_threshold(self) -> None:
        now = datetime.now(timezone.utc)
        timestamps = [now - timedelta(seconds=i) for i in range(3)]
        self.assertFalse(is_flooding(timestamps, window_seconds=10, max_messages=5))

    def test_is_flooding_above_threshold(self) -> None:
        now = datetime.now(timezone.utc)
        timestamps = [now - timedelta(seconds=i) for i in range(6)][::-1]
        self.assertTrue(is_flooding(timestamps, window_seconds=10, max_messages=5))

    def test_is_flooding_ignores_old_messages_outside_window(self) -> None:
        now = datetime.now(timezone.utc)
        # 5 сообщений, но раскиданы на час — это не флуд
        timestamps = [now - timedelta(minutes=12 * i) for i in range(5)][::-1]
        self.assertFalse(is_flooding(timestamps, window_seconds=10, max_messages=5))

    def test_evaluate_message_flags_invite_link(self) -> None:
        verdict = evaluate_message("Подпишись t.me/joinchat/xxx")
        self.assertTrue(verdict.is_spam)
        self.assertIn("invite_link", verdict.reasons)

    def test_evaluate_message_clean_text(self) -> None:
        verdict = evaluate_message("Не забудьте про родительское собрание в пятницу")
        self.assertFalse(verdict.is_spam)
        self.assertEqual(verdict.reasons, [])

    def test_evaluate_message_too_many_links(self) -> None:
        verdict = evaluate_message("a.com b.com c.com d.com", max_links=2)
        self.assertTrue(verdict.is_spam)
        self.assertTrue(any(r.startswith("too_many_links") for r in verdict.reasons))


class ProfanityFilterTests(unittest.TestCase):
    """Используются синтетические слова-плейсхолдеры ('badword', 'forbidterm'),
    а не реальная лексика — см. wordlists/README.md: продукт сознательно не
    поставляется с зашитым списком ругательств, поэтому и тесты движка не
    должны на них ссылаться.
    """

    def test_normalize_token_handles_leetspeak(self) -> None:
        self.assertEqual(_normalize_token("b4dw0rd"), "badword")

    def test_exact_match_high_confidence(self) -> None:
        wordlist = frozenset({"badword"})
        verdict = check_text("ты badword конечно", wordlist)
        self.assertEqual(verdict, ProfanityVerdict(True, "high", "badword"))

    def test_leetspeak_evasion_still_caught_as_high_confidence(self) -> None:
        wordlist = frozenset({"badword"})
        verdict = check_text("ты b4dw0rd конечно", wordlist)
        self.assertTrue(verdict.matched)
        self.assertEqual(verdict.confidence, "high")

    def test_spaced_out_evasion_caught_as_low_confidence(self) -> None:
        wordlist = frozenset({"badword"})
        verdict = check_text("b a d w o r d", wordlist)
        # Буквы разбиты пробелами — попадает только в "склеенную" проверку
        self.assertTrue(verdict.matched)
        self.assertEqual(verdict.confidence, "low")

    def test_clean_text_no_match(self) -> None:
        wordlist = frozenset({"badword"})
        verdict = check_text("Сегодня отличная погода", wordlist)
        self.assertFalse(verdict.matched)

    def test_empty_wordlist_never_matches(self) -> None:
        verdict = check_text("что угодно тут может быть", frozenset())
        self.assertFalse(verdict.matched)


class CaptchaTests(unittest.TestCase):
    def test_correct_answer_is_among_options(self) -> None:
        for _ in range(50):  # генерация случайна — гоняем много раз
            captcha = generate_math_captcha()
            self.assertIn(captcha.correct_answer, captcha.options)

    def test_options_are_unique(self) -> None:
        for _ in range(50):
            captcha = generate_math_captcha()
            self.assertEqual(len(captcha.options), len(set(captcha.options)))

    def test_correct_answer_matches_question_math(self) -> None:
        for _ in range(50):
            captcha = generate_math_captcha()
            a_str, operator, b_str, _ = captcha.question.replace("=", "").split()
            a, b = int(a_str), int(b_str)
            expected = a + b if operator == "+" else a - b
            self.assertEqual(captcha.correct_answer, expected)

    def test_no_negative_options(self) -> None:
        for _ in range(50):
            captcha = generate_math_captcha()
            self.assertTrue(all(opt >= 0 for opt in captcha.options))


if __name__ == "__main__":
    unittest.main()
