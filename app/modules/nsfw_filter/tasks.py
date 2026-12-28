"""Celery-задача сканирования видео на откровенный контент — асинхронный
аналог NsfwFilterMiddleware для фото, но НЕ синхронная проверка внутри
middleware: скачивание видео + декодирование кадров может занимать секунды
и десятки секунд, а middleware не должен задерживать обработку остальных
апдейтов на это время. Видео поэтому кратко остаётся видимым в группе до
завершения сканирования — тот же компромисс, на который в этой ситуации
идут все подобные системы модерации видео, не только эта.

Реальный вызов из middleware — через `.apply_async(..., queue="media_processing")`,
не напрямую: маршрутизация в отдельную очередь настроена в app/celery_app.py.
"""
from __future__ import annotations

import asyncio
import tempfile

import cv2
from aiogram import Bot

from app.celery_app import celery_app
from app.config import get_settings
from app.db.base import get_session
from app.db.models import ModerationAction, ModerationEvent
from app.modules.nsfw_filter.classifier import score_image
from app.modules.nsfw_filter.logic import should_flag
from app.modules.nsfw_filter.video import sample_frame_indices
from app.utils.logger import get_logger

logger = get_logger(component="nsfw_video_task")


async def _scan_video(chat_id: int, message_id: int, group_id: int, db_user_id: int, file_id: str) -> None:
    settings = get_settings()
    bot = Bot(token=settings.bot_token)

    try:
        file_info = await bot.get_file(file_id)
        file_bytes_io = await bot.download_file(file_info.file_path)

        # cv2.VideoCapture читает с диска, а не из памяти напрямую — временный
        # файл нужен только для этого и удаляется автоматически при выходе
        # из `with` (delete=True по умолчанию).
        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            tmp.write(file_bytes_io.read())
            tmp.flush()

            capture = cv2.VideoCapture(tmp.name)
            try:
                fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
                frame_count = capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0
                duration = frame_count / fps if fps else 0.0

                threshold = settings.nsfw_score_threshold
                max_score = 0.0
                flagged = False

                for index in sample_frame_indices(duration, fps, settings.nsfw_video_sample_interval_seconds):
                    capture.set(cv2.CAP_PROP_POS_FRAMES, index)
                    ok, frame = capture.read()
                    if not ok:
                        continue  # повреждённый/недостижимый кадр — пропускаем, не прерываем сканирование целиком

                    ok, encoded = cv2.imencode(".jpg", frame)
                    if not ok:
                        continue

                    score = score_image(encoded.tobytes())
                    if score is None:
                        # Классификатор не настроен/не смог загрузиться — тот
                        # же fail-open, что и для фото (см. classifier.py):
                        # прекращаем сканирование этого видео целиком, а не
                        # пытаемся кадр за кадром безуспешно.
                        return

                    max_score = max(max_score, score)
                    if should_flag(score, threshold=threshold):
                        flagged = True
                        break
            finally:
                capture.release()

        if not flagged:
            return

        await bot.delete_message(chat_id=chat_id, message_id=message_id)
        async with get_session() as session:
            session.add(
                ModerationEvent(
                    group_id=group_id,
                    target_user_id=db_user_id,
                    actor_user_id=None,  # решение принял классификатор, не человек
                    action=ModerationAction.WARN,
                    reason=f"nsfw_filter_video: score={max_score:.2f}",
                )
            )
            await session.commit()
        logger.info("nsfw_video_removed", group_id=group_id, score=round(max_score, 2))
    except Exception as exc:  # noqa: BLE001 — сбой сканирования одного видео не должен ронять весь Celery-воркер
        logger.warning("nsfw_video_scan_failed", group_id=group_id, error=str(exc))
    finally:
        await bot.session.close()


@celery_app.task(name="app.modules.nsfw_filter.tasks.scan_video_for_nsfw")
def scan_video_for_nsfw(chat_id: int, message_id: int, group_id: int, db_user_id: int, file_id: str) -> None:
    asyncio.run(_scan_video(chat_id, message_id, group_id, db_user_id, file_id))
