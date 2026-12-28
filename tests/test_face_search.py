from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from app.modules.face_search.formatting import (
    format_ask_for_photo,
    format_child_no_profile,
    format_child_not_found,
    format_choose_range,
    format_consent_text,
    format_data_deleted,
    format_delete_usage,
    format_engine_unavailable,
    format_enrollment_cancelled,
    format_enrollment_success,
    format_face_status,
    format_feature_globally_disabled,
    format_find_usage,
    format_module_disabled,
    format_multiple_faces_detected,
    format_no_children_registered,
    format_no_face_detected,
    format_no_matches_in_range,
    format_no_profile_to_delete,
    format_range_button_label,
    format_scanning_not_active,
    format_search_results_header,
)
from app.modules.face_search.matching import (
    DEFAULT_MATCH_THRESHOLD,
    FaceCandidate,
    cosine_similarity,
    find_best_match,
)
from app.modules.face_search.ranges import RANGE_CODES, is_valid_range_code, range_cutoff


class CosineSimilarityTests(unittest.TestCase):
    def test_identical_vectors_similarity_is_one(self) -> None:
        vec = [1.0, 2.0, 3.0]
        self.assertAlmostEqual(cosine_similarity(vec, vec), 1.0, places=9)

    def test_opposite_vectors_similarity_is_negative_one(self) -> None:
        a = [1.0, 0.0]
        b = [-1.0, 0.0]
        self.assertAlmostEqual(cosine_similarity(a, b), -1.0, places=9)

    def test_orthogonal_vectors_similarity_is_zero(self) -> None:
        a = [1.0, 0.0]
        b = [0.0, 1.0]
        self.assertAlmostEqual(cosine_similarity(a, b), 0.0, places=9)

    def test_scale_invariant(self) -> None:
        """Косинусное сходство не зависит от длины вектора — только от
        направления, это и есть весь смысл использования именно его, а не
        евклидова расстояния."""
        a = [1.0, 2.0, 3.0]
        b = [2.0, 4.0, 6.0]  # то же направление, другая длина
        self.assertAlmostEqual(cosine_similarity(a, b), 1.0, places=9)

    def test_zero_vector_returns_zero_not_error(self) -> None:
        """Деление на ноль-норму не должно ронять сравнение — на практике
        живая модель не должна выдавать нулевой вектор, но защититься дёшево."""
        self.assertEqual(cosine_similarity([0.0, 0.0], [1.0, 1.0]), 0.0)

    def test_mismatched_length_raises(self) -> None:
        with self.assertRaises(ValueError):
            cosine_similarity([1.0, 2.0], [1.0, 2.0, 3.0])


class FindBestMatchTests(unittest.TestCase):
    def test_finds_closest_candidate_above_threshold(self) -> None:
        target = [1.0, 0.0, 0.0]
        candidates = [
            FaceCandidate(child_id=1, embedding=[0.0, 1.0, 0.0]),  # ортогонален, не похож
            FaceCandidate(child_id=2, embedding=[0.99, 0.01, 0.0]),  # почти идентичен
        ]
        result = find_best_match(target, candidates, threshold=0.5)
        self.assertIsNotNone(result)
        child_id, score = result
        self.assertEqual(child_id, 2)
        self.assertGreater(score, 0.9)

    def test_no_candidate_above_threshold_returns_none(self) -> None:
        target = [1.0, 0.0]
        candidates = [FaceCandidate(child_id=1, embedding=[0.0, 1.0])]
        self.assertIsNone(find_best_match(target, candidates, threshold=0.5))

    def test_empty_candidates_returns_none(self) -> None:
        self.assertIsNone(find_best_match([1.0, 0.0], [], threshold=0.5))

    def test_uses_default_threshold_when_not_specified(self) -> None:
        target = [1.0, 0.0]
        # Сходство ровно на грани дефолтного порога намеренно не проверяем
        # (хрупко к изменению константы) — проверяем сам факт, что параметр
        # можно не передавать явно.
        candidates = [FaceCandidate(child_id=1, embedding=[1.0, 0.0])]
        result = find_best_match(target, candidates)
        self.assertIsNotNone(result)

    def test_picks_single_best_not_just_first_above_threshold(self) -> None:
        target = [1.0, 0.0, 0.0]
        candidates = [
            FaceCandidate(child_id=1, embedding=[0.9, 0.1, 0.0]),  # тоже выше порога, но хуже
            FaceCandidate(child_id=2, embedding=[1.0, 0.0, 0.0]),  # лучшее совпадение, и оно ВТОРОЕ по порядку
        ]
        result = find_best_match(target, candidates, threshold=0.5)
        self.assertEqual(result[0], 2)

    def test_default_threshold_is_reasonable(self) -> None:
        self.assertTrue(0.3 <= DEFAULT_MATCH_THRESHOLD <= 0.6)


class FormattingTests(unittest.TestCase):
    def test_ask_for_photo_includes_child_name_both_languages(self) -> None:
        self.assertIn("Аня", format_ask_for_photo("Аня", "ru"))
        self.assertIn("Aziza", format_ask_for_photo("Aziza", "uz"))

    def test_consent_text_ru_covers_all_required_disclosure_points(self) -> None:
        """docs/COMPLIANCE.md требует полного текста согласия, а не чекбокса
        мелким шрифтом — здесь фиксируем, что все обязательные пункты
        реально присутствуют в тексте, а не только что функция не падает."""
        text = format_consent_text("Аня", "ru")
        self.assertIn("Аня", text)
        self.assertIn("НЕ сохраняется", text)  # само фото не хранится
        self.assertIn("/add_child", text)  # отдельность от обычного согласия
        self.assertIn("/delete_child_data", text)  # право на отзыв
        self.assertIn("только на этом сервере", text)  # не уходит вовне

    def test_consent_text_uz_covers_all_required_disclosure_points(self) -> None:
        text = format_consent_text("Aziza", "uz")
        self.assertIn("Aziza", text)
        self.assertIn("SAQLANMAYDI", text)
        self.assertIn("/add_child", text)
        self.assertIn("/delete_child_data", text)

    def test_enrollment_success_mentions_find_command(self) -> None:
        self.assertIn("/find_child", format_enrollment_success("Аня", "ru"))
        self.assertIn("/find_child", format_enrollment_success("Aziza", "uz"))

    def test_enrollment_cancelled_ru(self) -> None:
        self.assertEqual(format_enrollment_cancelled("ru"), "Отменено, ничего не сохранено.")

    def test_no_face_detected_ru(self) -> None:
        self.assertIn("Не нашёл лица", format_no_face_detected("ru"))

    def test_multiple_faces_detected_includes_count(self) -> None:
        self.assertIn("3", format_multiple_faces_detected(3, "ru"))
        self.assertIn("3", format_multiple_faces_detected(3, "uz"))

    def test_engine_unavailable_both_languages(self) -> None:
        self.assertTrue(format_engine_unavailable("ru"))
        self.assertTrue(format_engine_unavailable("uz"))

    def test_no_children_registered_mentions_add_child(self) -> None:
        self.assertIn("/add_child", format_no_children_registered("ru"))

    def test_child_not_found_includes_name(self) -> None:
        self.assertIn("Петров", format_child_not_found("Петров", "ru"))

    def test_feature_globally_disabled_both_languages(self) -> None:
        self.assertTrue(format_feature_globally_disabled("ru"))
        self.assertTrue(format_feature_globally_disabled("uz"))

    def test_module_disabled_mentions_settings(self) -> None:
        self.assertIn("/settings", format_module_disabled("ru"))
        self.assertIn("/settings", format_module_disabled("uz"))

    def test_scanning_not_active_shows_progress_fraction(self) -> None:
        result = format_scanning_not_active(2, 5, "ru")
        self.assertIn("2/5", result)

    def test_face_status_zero_children_ru(self) -> None:
        self.assertEqual(
            format_face_status(0, 0, "ru"), "В этой группе пока нет зарегистрированных детей."
        )

    def test_face_status_all_consented_shows_active_ru(self) -> None:
        result = format_face_status(3, 3, "ru")
        self.assertIn("3/3", result)
        self.assertIn("АКТИВНО", result)

    def test_face_status_partial_consent_shows_waiting_ru(self) -> None:
        result = format_face_status(1, 3, "ru")
        self.assertIn("1/3", result)
        self.assertIn("ожидание", result)

    def test_face_status_all_consented_shows_active_uz(self) -> None:
        result = format_face_status(2, 2, "uz")
        self.assertIn("FAOL", result)

    def test_no_matches_in_range_includes_child_name_and_range(self) -> None:
        result = format_no_matches_in_range("Аня", "7d", "ru")
        self.assertIn("Аня", result)
        self.assertIn("неделю", result)

    def test_search_results_header_includes_count_name_and_range(self) -> None:
        result = format_search_results_header("Аня", 7, "7d", "ru")
        self.assertIn("Аня", result)
        self.assertIn("7", result)
        self.assertIn("неделю", result)

    def test_search_results_header_all_time_has_no_dangling_parens(self) -> None:
        """Раньше здесь была опечатка ('en_all' вместо 'all') — при языке en
        и диапазоне 'all' подстановка суффикса молча проваливалась бы в
        пустую строку. Явно фиксируем, что суффикс присутствует."""
        result = format_search_results_header("Anya", 3, "all", "en")
        self.assertIn("all time", result)

    def test_data_deleted_includes_child_name(self) -> None:
        self.assertIn("Аня", format_data_deleted("Аня", "ru"))

    def test_no_profile_to_delete_includes_child_name(self) -> None:
        self.assertIn("Аня", format_no_profile_to_delete("Аня", "ru"))

    def test_find_usage_shows_command(self) -> None:
        self.assertIn("/find_child", format_find_usage("ru"))
        self.assertIn("/find_child", format_find_usage("uz"))

    def test_delete_usage_shows_command(self) -> None:
        self.assertIn("/delete_child_data", format_delete_usage("ru"))

    def test_child_no_profile_mentions_enroll(self) -> None:
        self.assertIn("/enroll_face", format_child_no_profile("Аня", "ru"))
        self.assertIn("/enroll_face", format_child_no_profile("Aziza", "uz"))


class RangeCutoffTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 9, 22, 12, 0, tzinfo=timezone.utc)

    def test_all_time_has_no_cutoff(self) -> None:
        self.assertIsNone(range_cutoff("all", self.now))

    def test_one_day_cutoff(self) -> None:
        self.assertEqual(range_cutoff("1d", self.now), self.now - timedelta(days=1))

    def test_ten_days_cutoff(self) -> None:
        self.assertEqual(range_cutoff("10d", self.now), self.now - timedelta(days=10))

    def test_unknown_code_raises(self) -> None:
        with self.assertRaises(ValueError):
            range_cutoff("2 weeks", self.now)

    def test_is_valid_range_code(self) -> None:
        for code in RANGE_CODES:
            self.assertTrue(is_valid_range_code(code))
        self.assertFalse(is_valid_range_code("2 weeks"))
        self.assertFalse(is_valid_range_code(""))

    def test_range_codes_order_matches_button_order(self) -> None:
        """RANGE_CODES — единственный источник истины и для допустимых
        callback_data, и для порядка кнопок (handlers.py строит клавиатуру
        итерацией по этому кортежу) — от суток до «всё время»."""
        self.assertEqual(RANGE_CODES, ("1d", "3d", "7d", "10d", "30d", "all"))


class RangePickerFormattingTests(unittest.TestCase):
    def test_choose_range_includes_child_name_both_languages(self) -> None:
        self.assertIn("Аня", format_choose_range("Аня", "ru"))
        self.assertIn("Aziza", format_choose_range("Aziza", "uz"))

    def test_range_button_labels_all_codes_all_languages(self) -> None:
        """Каждый код должен иметь подпись на каждом языке — иначе кнопка
        показала бы голый код ('10d') вместо человекочитаемого текста."""
        for code in RANGE_CODES:
            for language in ("ru", "uz", "en"):
                label = format_range_button_label(code, language)
                self.assertNotEqual(label, code, f"нет подписи для {code}/{language}")

    def test_range_button_label_unknown_code_falls_back_to_code_itself(self) -> None:
        self.assertEqual(format_range_button_label("bogus", "ru"), "bogus")


if __name__ == "__main__":
    unittest.main()
