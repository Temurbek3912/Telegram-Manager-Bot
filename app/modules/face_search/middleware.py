"""outer_middleware, пятый в проекте — та же причина, что у остальных
четырёх (см. app/modules/moderation/middleware.py): должен увидеть
фото/видео раньше любого Router. В отличие от ModerationMiddleware/
NsfwFilterMiddleware/QuietHoursMiddleware — НИКОГДА не удаляет и не
блокирует сообщение, только индексирует совпадения для последующего
/find_child, поэтому всегда вызывает handler(event, data) дальше по
цепочке, независимо от результата.

Два независимых предохранителя проверяются здесь ПЕРЕД любой обработкой
изображения (см. app/modules/face_search/__init__.py): глобальный флаг
compliance_confirmed() и живая проверка group_biometric_consent_complete()
для конкретной группы. Для подавляющего большинства групп (пока не собраны
все согласия) это делает middleware почти нулевой стоимости — один быстрый
SQL-запрос и выход, без скачивания единого байта фото/видео.
"""
from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from aiogram import Bot, BaseMiddleware
from aiogram.types import Message, TelegramObject
from sqlalchemy import select

from app.config import get_settings
from app.db.base import get_session
from app.db.models import Child, FaceProfile, MediaFaceMatch
from app.db.queries import is_module_enabled
from app.modules.face_search import MODULE_KEY
from app.modules.face_search.consent import compliance_confirmed, group_biometric_consent_complete
from app.modules.face_search.engine import get_face_embeddings
from app.modules.face_search.matching import FaceCandidate, find_best_match
from app.modules.nsfw_filter.video import should_process_video
from app.utils.logger import get_logger

logger = get_logger(component="face_search_middleware")


class FaceScanMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or not (event.photo or event.video):
            return await handler(event, data)

        group_id = data.get("group_id")
        if group_id is None:
            return await handler(event, data)

        if not compliance_confirmed():
            return await handler(event, data)

        async with get_session() as session:
            if not await is_module_enabled(session, group_id, MODULE_KEY):
                return await handler(event, data)
            if not await group_biometric_consent_complete(session, group_id):
                return await handler(event, data)

            result = await session.execute(
                select(FaceProfile.child_id, FaceProfile.embedding_json)
                .join(Child, Child.id == FaceProfile.child_id)
                .where(Child.group_id == group_id)
            )
            candidates = [FaceCandidate(child_id=cid, embedding=json.loads(emb)) for cid, emb in result.all()]

        if candidates:
            if event.photo:
                await self._scan_photo(event, data, group_id, candidates)
            else:
                self._enqueue_video(event, group_id)

        return await handler(event, data)

    async def _scan_photo(
        self, event: Message, data: dict[str, Any], group_id: int, candidates: list[FaceCandidate]
    ) -> None:
        bot: Bot = data["bot"]
        file_id = event.photo[-1].file_id
        file_info = await bot.get_file(file_id)
        file_bytes_io = await bot.download_file(file_info.file_path)
        image_bytes = file_bytes_io.read()

        embeddings = get_face_embeddings(image_bytes)
        if not embeddings:
            return

        threshold = get_settings().face_search_match_threshold
        matches_found: dict[int, float] = {}
        for embedding in embeddings:
            match = find_best_match(embedding, candidates, threshold=threshold)
            if match is not None:
                child_id, score = match
                if child_id not in matches_found or score > matches_found[child_id]:
                    matches_found[child_id] = score

        if not matches_found:
            return

        async with get_session() as session:
            for child_id, score in matches_found.items():
                session.add(
                    MediaFaceMatch(
                        group_id=group_id,
                        message_id=event.message_id,
                        file_id=file_id,
                        media_type="photo",
                        child_id=child_id,
                        similarity_score=score,
                    )
                )
            await session.commit()
        logger.info("face_photo_matches_recorded", group_id=group_id, count=len(matches_found))

    def _enqueue_video(self, event: Message, group_id: int) -> None:
        # Импорт внутри функции — tasks.py тянет cv2 и Celery-приложение,
        # нужные только на этом пути (постановка в очередь), не на пути
        # обработки фото (тот же приём, что и в nsfw_filter/middleware.py).
        from app.modules.face_search.tasks import scan_video_for_faces

        settings = get_settings()
        video = event.video
        eligible = should_process_video(
            duration_seconds=video.duration,
            file_size_bytes=video.file_size,
            max_duration_seconds=settings.nsfw_video_max_duration_seconds,
            max_size_bytes=settings.nsfw_video_max_size_mb * 1024 * 1024,
        )
        if not eligible:
            return

        scan_video_for_faces.apply_async(
            kwargs={
                "chat_id": event.chat.id,
                "message_id": event.message_id,
                "group_id": group_id,
                "file_id": video.file_id,
            },
            queue="media_processing",
        )
