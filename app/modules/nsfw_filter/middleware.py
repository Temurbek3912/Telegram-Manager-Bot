"""outer_middleware, а не Router — та же причина, что и у ModerationMiddleware
(app/modules/moderation/middleware.py): должен увидеть фото/видео раньше,
чем media_antifraud_router (или любой будущий Router) успеет их забрать,
независимо от порядка include_router().

"Fail open": если классификатор не настроен или не смог загрузиться
(score_image() вернул None — см. classifier.py), контент пропускается БЕЗ
проверки, а не блокируется "на всякий случай". Альтернатива (блокировать
всё, пока модель не подключена) на практике означала бы, что модуль нельзя
включить в /settings до полной готовности инфраструктуры — хуже, чем
временно не иметь фильтра вовсе, особенно для группы, которая явно попросила
его включить.

Фото и видео обрабатываются принципиально по-разному внутри одного и того
же middleware (не разные модули — тумблер /settings один на оба):
- Фото проверяется СИНХРОННО прямо здесь: скачивание+инференс одного кадра
  занимает доли секунды, задержать на это обработку апдейта приемлемо.
- Видео только быстро проверяется на пригодность по метаданным (без
  скачивания — Video.duration/file_size уже есть в апдейте) и, если
  проходит, СТАВИТСЯ В ОЧЕРЕДЬ (Celery, см. tasks.py::scan_video_for_nsfw)
  — собственно сканирование может занимать секунды-десятки секунд и не
  должно задерживать обработку остальных сообщений бота.
"""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import Bot, BaseMiddleware
from aiogram.types import Message, TelegramObject

from app.config import get_settings
from app.db.base import get_session
from app.db.models import ModerationAction, ModerationEvent
from app.db.queries import is_module_enabled
from app.modules.nsfw_filter import MODULE_KEY
from app.modules.nsfw_filter.classifier import score_image
from app.modules.nsfw_filter.logic import should_flag
from app.modules.nsfw_filter.video import should_process_video
from app.utils.logger import get_logger

logger = get_logger(component="nsfw_filter_middleware")


class NsfwFilterMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or not (event.photo or event.video):
            return await handler(event, data)

        group_id = data.get("group_id")
        db_user_id = data.get("db_user_id")
        # group_id/db_user_id кладёт GroupContextMiddleware — она должна быть
        # зарегистрирована раньше (см. app/main.py). Их отсутствие означает
        # личный чат или сбой middleware выше — просто пропускаем.
        if group_id is None or db_user_id is None:
            return await handler(event, data)

        async with get_session() as session:
            if not await is_module_enabled(session, group_id, MODULE_KEY):
                return await handler(event, data)

        if event.photo:
            return await self._handle_photo(handler, event, data, group_id, db_user_id)
        return await self._handle_video(handler, event, data, group_id, db_user_id)

    async def _handle_photo(self, handler, event: Message, data: dict[str, Any], group_id: int, db_user_id: int) -> Any:
        bot: Bot = data["bot"]
        file_info = await bot.get_file(event.photo[-1].file_id)
        file_bytes_io = await bot.download_file(file_info.file_path)
        image_bytes = file_bytes_io.read()

        score = score_image(image_bytes)
        if score is None:
            return await handler(event, data)  # классификатор не настроен/не справился — пропускаем как есть

        threshold = get_settings().nsfw_score_threshold
        if not should_flag(score, threshold=threshold):
            return await handler(event, data)

        await event.delete()
        async with get_session() as session:
            session.add(
                ModerationEvent(
                    group_id=group_id,
                    target_user_id=db_user_id,
                    actor_user_id=None,  # решение принял классификатор, не человек
                    action=ModerationAction.WARN,
                    reason=f"nsfw_filter: score={score:.2f}",
                )
            )
            await session.commit()
        logger.info("nsfw_photo_removed", group_id=group_id, score=round(score, 2))
        return  # сообщение удалено — дальше по цепочке обрабатывать нечего

    async def _handle_video(self, handler, event: Message, data: dict[str, Any], group_id: int, db_user_id: int) -> Any:
        # Импорт внутри функции, а не наверху файла: tasks.py тянет cv2 и
        # Celery-приложение — тяжёлые зависимости, нужные только на этом
        # пути (постановка в очередь), не на пути обработки фото.
        from app.modules.nsfw_filter.tasks import scan_video_for_nsfw

        settings = get_settings()
        video = event.video
        eligible = should_process_video(
            duration_seconds=video.duration,
            file_size_bytes=video.file_size,
            max_duration_seconds=settings.nsfw_video_max_duration_seconds,
            max_size_bytes=settings.nsfw_video_max_size_mb * 1024 * 1024,
        )
        if not eligible:
            # Либо слишком длинное/большое, либо нет метаданных длительности —
            # пропускаем БЕЗ постановки в очередь, не пытаемся всё равно
            # скачать и обработать "на всякий случай" (см. video.py).
            return await handler(event, data)

        scan_video_for_nsfw.apply_async(
            kwargs={
                "chat_id": event.chat.id,
                "message_id": event.message_id,
                "group_id": group_id,
                "db_user_id": db_user_id,
                "file_id": video.file_id,
            },
            queue="media_processing",
        )
        # Не блокируем остальную обработку — видео сканируется в фоне и
        # ненадолго остаётся видимым в группе до завершения (см. docstring
        # модуля выше и tasks.py).
        return await handler(event, data)
