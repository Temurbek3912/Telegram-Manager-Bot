from __future__ import annotations

import unittest

from app.modules.nsfw_filter.video import sample_frame_indices, should_process_video


class ShouldProcessVideoTests(unittest.TestCase):
    def test_short_video_within_limits_eligible(self) -> None:
        self.assertTrue(
            should_process_video(
                duration_seconds=60, file_size_bytes=5_000_000, max_duration_seconds=300, max_size_bytes=20_000_000
            )
        )

    def test_video_over_duration_cap_rejected(self) -> None:
        """Ровно то, о чём просил Темурбек: полуторачасовой фильм не должен
        даже попадать в очередь на обработку."""
        self.assertFalse(
            should_process_video(
                duration_seconds=5400, file_size_bytes=None, max_duration_seconds=300, max_size_bytes=20_000_000
            )
        )

    def test_video_at_exact_duration_cap_eligible(self) -> None:
        self.assertTrue(
            should_process_video(
                duration_seconds=300, file_size_bytes=None, max_duration_seconds=300, max_size_bytes=20_000_000
            )
        )

    def test_video_over_size_cap_rejected(self) -> None:
        self.assertFalse(
            should_process_video(
                duration_seconds=60, file_size_bytes=25_000_000, max_duration_seconds=300, max_size_bytes=20_000_000
            )
        )

    def test_missing_duration_rejected_not_assumed_ok(self) -> None:
        """Нет данных о длительности — не гадаем, что видео короткое (см.
        docstring should_process_video)."""
        self.assertFalse(
            should_process_video(
                duration_seconds=None, file_size_bytes=1_000_000, max_duration_seconds=300, max_size_bytes=20_000_000
            )
        )

    def test_zero_duration_rejected(self) -> None:
        self.assertFalse(
            should_process_video(
                duration_seconds=0, file_size_bytes=1_000_000, max_duration_seconds=300, max_size_bytes=20_000_000
            )
        )

    def test_missing_file_size_does_not_block_by_itself(self) -> None:
        """file_size может отсутствовать в метаданных Telegram — отсутствие
        этого конкретного поля не должно само по себе отклонять видео,
        прошедшее по длительности."""
        self.assertTrue(
            should_process_video(
                duration_seconds=60, file_size_bytes=None, max_duration_seconds=300, max_size_bytes=20_000_000
            )
        )


class SampleFrameIndicesTests(unittest.TestCase):
    def test_produces_expected_step(self) -> None:
        # 10 секунд видео, 25 fps, кадр раз в 2 секунды -> шаг 50 кадров
        result = sample_frame_indices(duration_seconds=10, fps=25, sample_every_seconds=2)
        self.assertEqual(result, [0, 50, 100, 150, 200])

    def test_reduces_inference_count_significantly(self) -> None:
        """Ключевое свойство, ради которого всё затевалось: сэмплов на
        порядок меньше, чем кадров в видео (см. docstring sample_frame_indices
        про экономию, о которой просил Темурбек)."""
        total_frames = int(60 * 25)  # минута видео на 25 fps = 1500 кадров
        sampled = sample_frame_indices(duration_seconds=60, fps=25, sample_every_seconds=2)
        self.assertLess(len(sampled), total_frames / 10)

    def test_zero_duration_returns_empty(self) -> None:
        self.assertEqual(sample_frame_indices(0, 25, 2), [])

    def test_zero_fps_returns_empty(self) -> None:
        self.assertEqual(sample_frame_indices(60, 0, 2), [])

    def test_zero_sample_interval_returns_empty(self) -> None:
        self.assertEqual(sample_frame_indices(60, 25, 0), [])

    def test_very_short_video_still_samples_at_least_one_frame(self) -> None:
        result = sample_frame_indices(duration_seconds=1, fps=25, sample_every_seconds=2)
        self.assertEqual(result, [0])


if __name__ == "__main__":
    unittest.main()
