"""Решения "стоит ли вообще обрабатывать это видео" и "какие кадры взять
для проверки" — отдельно от tasks.py по той же причине, что и logic.py для
фото: tasks.py нужны cv2/aiogram/Celery, которых нет в песочнице, а эти
решения — чистая арифметика, тестируемая без них.
"""
from __future__ import annotations


def should_process_video(
    duration_seconds: int | None,
    file_size_bytes: int | None,
    max_duration_seconds: int,
    max_size_bytes: int,
) -> bool:
    """duration_seconds/file_size_bytes берутся из метаданных, которые
    Telegram уже прислал вместе с сообщением (Video.duration,
    Video.file_size) — не требуют скачивания файла, поэтому эта проверка
    выполняется синхронно в middleware ДО постановки Celery-задачи в очередь,
    а не внутри неё: слишком длинное/большое видео не должно даже попадать в
    media_processing.
    """
    if not duration_seconds or duration_seconds <= 0:
        # Нет данных о длительности — не гадаем, пропускаем без обработки,
        # а не считаем "подходящим по умолчанию": Video.duration обязателен
        # по спецификации Bot API, но лучше не полагаться на предположение.
        return False
    if duration_seconds > max_duration_seconds:
        return False
    if file_size_bytes is not None and file_size_bytes > max_size_bytes:
        return False
    return True


def sample_frame_indices(duration_seconds: float, fps: float, sample_every_seconds: float) -> list[int]:
    """Номера кадров для проверки, а не покадровый перебор. При типичных
    24-30 кадрах/сек и sample_every_seconds=2 это ~12-15x меньше инференсов
    классификатора на ту же минуту видео, чем покадровая обработка — именно
    та экономия, которую просил Темурбек ("не должен загружать сервер").
    """
    if duration_seconds <= 0 or fps <= 0 or sample_every_seconds <= 0:
        return []
    total_frames = int(duration_seconds * fps)
    step = max(1, round(fps * sample_every_seconds))
    return list(range(0, total_frames, step))
