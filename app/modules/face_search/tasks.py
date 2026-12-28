"""Celery-задача сканирования видео на лица зарегистрированных детей —
асинхронный аналог nsfw_filter/tasks.py::scan_video_for_nsfw. Та же очередь
media_processing, тот же приём сэмплирования кадров — sample_frame_indices
и should_process_video переиспользуются из nsfw_filter/video.py напрямую,
не копируются: именно это и предполагалось в docs/ROADMAP.md ещё до начала
этой фазы ("скорее всего, можно будет переиспользовать").

Никогда не удаляет сообщение — только записывает найденные совпадения в
media_face_matches, для последующего /find_child.
"""
from __future__ import annotations

import asyncio
import json
import tempfile

import cv2
from aiogram import Bot
from sqlalchemy import select

from app.celery_app import celery_app
from app.config import get_settings
from app.db.base import get_session
from app.db.models import Child, FaceProfile, MediaFaceMatch
from app.db.queries import is_module_enabled
from app.modules.face_search import MODULE_KEY
from app.modules.face_search.consent import compliance_confirmed, group_biometric_consent_complete
from app.modules.face_search.engine import get_face_embeddings
from app.modules.face_search.matching import FaceCandidate, find_best_match
from app.modules.nsfw_filter.video import sample_frame_indices
from app.utils.logger import get_logger

logger = get_logger(component="face_search_video_task")


async def _scan_video(chat_id: int, message_id: int, group_id: int, file_id: str) -> None:
    settings = get_settings()

    # Тот же двойной замок, что и в middleware.py — проверяем заново, а не
    # доверяем, что раз задачу поставили в очередь, условия всё ещё
    # выполняются: между постановкой и выполнением могло пройти время,
    # владелец мог выключить модуль или флаг могли снять.
    if not compliance_confirmed():
        return

    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            return
        if not await group_biometric_consent_complete(session, group_id):
            return

        result = await session.execute(
            select(FaceProfile.child_id, FaceProfile.embedding_json)
            .join(Child, Child.id == FaceProfile.child_id)
            .where(Child.group_id == group_id)
        )
        candidates = [FaceCandidate(child_id=cid, embedding=json.loads(emb)) for cid, emb in result.all()]

    if not candidates:
        return

    bot = Bot(token=settings.bot_token)
    try:
        file_info = await bot.get_file(file_id)
        file_bytes_io = await bot.download_file(file_info.file_path)

        with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
            tmp.write(file_bytes_io.read())
            tmp.flush()

            capture = cv2.VideoCapture(tmp.name)
            try:
                fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
                frame_count = capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0
                duration = frame_count / fps if fps else 0.0

                threshold = settings.face_search_match_threshold
                matches_found: dict[int, float] = {}

                for index in sample_frame_indices(duration, fps, settings.nsfw_video_sample_interval_seconds):
                    capture.set(cv2.CAP_PROP_POS_FRAMES, index)
                    ok, frame = capture.read()
                    if not ok:
                        continue
                    ok, encoded = cv2.imencode(".jpg", frame)
                    if not ok:
                        continue

                    embeddings = get_face_embeddings(encoded.tobytes())
                    if not embeddings:
                        continue

                    for embedding in embeddings:
                        match = find_best_match(embedding, candidates, threshold=threshold)
                        if match is not None:
                            child_id, score = match
                            if child_id not in matches_found or score > matches_found[child_id]:
                                matches_found[child_id] = score
            finally:
                capture.release()

        if not matches_found:
            return

        async with get_session() as session:
            for child_id, score in matches_found.items():
                session.add(
                    MediaFaceMatch(
                        group_id=group_id,
                        message_id=message_id,
                        file_id=file_id,
                        media_type="video",
                        child_id=child_id,
                        similarity_score=score,
                    )
                )
            await session.commit()
        logger.info("face_video_matches_recorded", group_id=group_id, count=len(matches_found))
    except Exception as exc:  # noqa: BLE001 — сбой сканирования одного видео не должен ронять весь Celery-воркер
        logger.warning("face_video_scan_failed", group_id=group_id, error=str(exc))
    finally:
        await bot.session.close()


@celery_app.task(name="app.modules.face_search.tasks.scan_video_for_faces")
def scan_video_for_faces(chat_id: int, message_id: int, group_id: int, file_id: str) -> None:
    asyncio.run(_scan_video(chat_id, message_id, group_id, file_id))
