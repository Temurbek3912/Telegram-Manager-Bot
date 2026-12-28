from __future__ import annotations

import unittest

from app.i18n.translator import Translator, available_languages
from app.modules.hashtags.constants import Topic, append_hashtag, hashtag_for


class TranslatorTests(unittest.TestCase):
    def test_known_key_in_russian(self) -> None:
        t = Translator("ru")
        self.assertIn("Здравствуйте", t.get("onboarding.welcome"))

    def test_known_key_in_uzbek(self) -> None:
        t = Translator("uz")
        self.assertIn("Assalomu alaykum", t.get("onboarding.welcome"))

    def test_known_key_in_english(self) -> None:
        t = Translator("en")
        self.assertIn("Hello", t.get("onboarding.welcome"))

    def test_missing_key_falls_back_visibly(self) -> None:
        t = Translator("ru")
        result = t.get("this.key.does.not.exist")
        self.assertEqual(result, "[[missing:this.key.does.not.exist]]")

    def test_missing_language_falls_back_to_russian(self) -> None:
        t = Translator("fr")  # французский не поддерживается продуктом
        result = t.get("onboarding.welcome")
        self.assertIn("Здравствуйте", result)

    def test_parameter_substitution(self) -> None:
        t = Translator("ru")
        result = t.get("settings.updated", module_name="Антифрод", state="включено")
        self.assertEqual(result, "Готово: «Антифрод» теперь включено.")

    def test_all_locale_files_exist(self) -> None:
        self.assertEqual(set(available_languages()), {"ru", "uz", "en"})

    def test_all_locales_have_identical_key_sets(self) -> None:
        """Расхождение ключей между локалями — источник тихих [[missing:...]]
        в проде; здесь ловим его в CI, а не при живой демонстрации боту."""
        import json

        from app.i18n.translator import LOCALES_DIR

        key_sets = {
            path.stem: set(json.loads(path.read_text(encoding="utf-8")))
            for path in LOCALES_DIR.glob("*.json")
        }
        languages = list(key_sets)
        baseline = key_sets[languages[0]]
        for language in languages[1:]:
            self.assertEqual(
                key_sets[language], baseline, f"Key mismatch between {languages[0]} and {language}"
            )


class HashtagTests(unittest.TestCase):
    def test_hashtag_for_food(self) -> None:
        self.assertEqual(hashtag_for(Topic.FOOD), "#питание")

    def test_append_hashtag_adds_when_missing(self) -> None:
        result = append_hashtag("Сегодня на обед плов", Topic.FOOD)
        self.assertTrue(result.endswith("#питание"))
        self.assertIn("Сегодня на обед плов", result)

    def test_append_hashtag_is_idempotent(self) -> None:
        once = append_hashtag("Отчёт по питанию", Topic.FOOD)
        twice = append_hashtag(once, Topic.FOOD)
        self.assertEqual(once, twice)
        self.assertEqual(twice.count("#питание"), 1)

    def test_append_hashtag_on_empty_text(self) -> None:
        result = append_hashtag("", Topic.HOMEWORK)
        self.assertEqual(result, "#дз")


if __name__ == "__main__":
    unittest.main()
