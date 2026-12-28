from __future__ import annotations

import unittest

from app.modules.notes.formatting import (
    format_invalid_note_args,
    format_module_disabled,
    format_note_not_found,
    format_note_removed,
    format_note_saved,
    format_notes_list,
    format_only_content_managers,
)
from app.modules.notes.parsing import extract_hashtag_trigger, is_valid_key, normalize_key, parse_note_add_args


class NormalizeKeyTests(unittest.TestCase):
    def test_strips_hash_prefix(self) -> None:
        self.assertEqual(normalize_key("#Правила"), "правила")

    def test_lowercases(self) -> None:
        self.assertEqual(normalize_key("МЕНЮ"), "меню")

    def test_strips_whitespace(self) -> None:
        self.assertEqual(normalize_key("  меню  "), "меню")

    def test_without_hash_prefix_unchanged_besides_case(self) -> None:
        self.assertEqual(normalize_key("Расписание"), "расписание")


class IsValidKeyTests(unittest.TestCase):
    def test_cyrillic_key_valid(self) -> None:
        self.assertTrue(is_valid_key("правила"))

    def test_latin_key_valid(self) -> None:
        self.assertTrue(is_valid_key("rules"))

    def test_underscore_valid(self) -> None:
        self.assertTrue(is_valid_key("school_menu"))

    def test_empty_key_invalid(self) -> None:
        self.assertFalse(is_valid_key(""))

    def test_key_with_space_invalid(self) -> None:
        self.assertFalse(is_valid_key("два слова"))

    def test_key_with_hash_invalid(self) -> None:
        """normalize_key уже должен был убрать '#' — если он всё же остался,
        значит это не ключ, а что-то другое."""
        self.assertFalse(is_valid_key("#правила"))

    def test_key_too_long_invalid(self) -> None:
        self.assertFalse(is_valid_key("a" * 65))

    def test_key_at_max_length_valid(self) -> None:
        self.assertTrue(is_valid_key("a" * 64))


class ParseNoteAddArgsTests(unittest.TestCase):
    def test_parses_key_and_text(self) -> None:
        result = parse_note_add_args("меню | Сегодня на обед плов")
        self.assertIsNotNone(result)
        self.assertEqual(result.key, "меню")
        self.assertEqual(result.text, "Сегодня на обед плов")

    def test_text_may_contain_further_pipes(self) -> None:
        result = parse_note_add_args("правила | Пункт 1 | Пункт 2")
        self.assertIsNotNone(result)
        self.assertEqual(result.text, "Пункт 1 | Пункт 2")

    def test_missing_separator_returns_none(self) -> None:
        self.assertIsNone(parse_note_add_args("просто текст без разделителя"))

    def test_invalid_key_returns_none(self) -> None:
        self.assertIsNone(parse_note_add_args("два слова | текст"))

    def test_empty_text_returns_none(self) -> None:
        self.assertIsNone(parse_note_add_args("меню |   "))

    def test_key_leading_hash_is_stripped_and_accepted(self) -> None:
        result = parse_note_add_args("#меню | текст")
        self.assertIsNotNone(result)
        self.assertEqual(result.key, "меню")


class ExtractHashtagTriggerTests(unittest.TestCase):
    def test_bare_hashtag_message_extracted(self) -> None:
        self.assertEqual(extract_hashtag_trigger("#правила"), "правила")

    def test_case_and_whitespace_normalized(self) -> None:
        self.assertEqual(extract_hashtag_trigger("  #ПРАВИЛА  "), "правила")

    def test_hashtag_with_extra_words_not_a_trigger(self) -> None:
        """Не триггер, если хэштег — часть более длинного сообщения, а не
        всё сообщение целиком (см. docstring extract_hashtag_trigger)."""
        self.assertIsNone(extract_hashtag_trigger("посмотрите #правила пожалуйста"))

    def test_message_without_hash_not_a_trigger(self) -> None:
        self.assertIsNone(extract_hashtag_trigger("правила"))

    def test_hashtag_with_invalid_chars_not_a_trigger(self) -> None:
        self.assertIsNone(extract_hashtag_trigger("#два слова"))

    def test_empty_message_not_a_trigger(self) -> None:
        self.assertIsNone(extract_hashtag_trigger(""))


class NotesFormattingTests(unittest.TestCase):
    def test_saved_ru(self) -> None:
        self.assertEqual(format_note_saved("меню", "ru"), "✅ Заметка #меню сохранена.")

    def test_saved_uz(self) -> None:
        self.assertEqual(format_note_saved("menu", "uz"), "✅ #menu eslatmasi saqlandi.")

    def test_removed_ru(self) -> None:
        self.assertEqual(format_note_removed("меню", "ru"), "🗑 Заметка #меню удалена.")

    def test_not_found_ru(self) -> None:
        self.assertEqual(format_note_not_found("меню", "ru"), "Заметки #меню нет.")

    def test_invalid_args_mentions_command_both_languages(self) -> None:
        self.assertIn("/note_add", format_invalid_note_args("ru"))
        self.assertIn("/note_add", format_invalid_note_args("uz"))

    def test_notes_list_empty_ru(self) -> None:
        self.assertEqual(format_notes_list([], "ru"), "Заметок пока нет.")

    def test_notes_list_empty_uz(self) -> None:
        self.assertEqual(format_notes_list([], "uz"), "Hozircha eslatmalar yo'q.")

    def test_notes_list_sorted_and_joined(self) -> None:
        """Ключи должны идти в отсортированном порядке независимо от порядка
        на входе — иначе список из /notes выглядел бы случайно перемешанным
        при каждом вызове (порядок из БД не гарантирован)."""
        result = format_notes_list(["меню", "адрес", "расписание"], "ru")
        self.assertIn("#адрес #меню #расписание", result)

    def test_notes_list_each_key_prefixed_with_hash(self) -> None:
        result = format_notes_list(["меню"], "ru")
        self.assertIn("#меню", result)

    def test_only_content_managers_ru(self) -> None:
        self.assertIn("владелец", format_only_content_managers("ru"))

    def test_module_disabled_mentions_settings_both_languages(self) -> None:
        self.assertIn("/settings", format_module_disabled("ru"))
        self.assertIn("/settings", format_module_disabled("uz"))


if __name__ == "__main__":
    unittest.main()
