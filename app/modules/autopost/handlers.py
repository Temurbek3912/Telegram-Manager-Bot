from __future__ import annotations

from datetime import datetime

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import ScheduledPost, ScheduledPostStatus
from app.db.queries import is_group_owner, is_module_enabled
from app.modules.autopost import MODULE_KEY
from app.modules.autopost.formatting import (
    ScheduledPostSummary,
    format_cancelled,
    format_confirmation,
    format_scheduled_list,
)
from app.modules.autopost.parsing import is_in_past, parse_schedule_args

router = Router(name=MODULE_KEY)

_USAGE_HINT = {
    "ru": (
        "Формат: /schedule ДД.ММ.ГГГГ ЧЧ:ММ | Текст поста\n\n"
        "Пример: /schedule 10.09.2026 09:00 | Не забудьте спортивную форму в понедельник"
    ),
    "uz": (
        "Format: /schedule KK.OO.YYYY SS:DD | Post matni\n\n"
        "Misol: /schedule 10.09.2026 09:00 | Dushanba kuni sport formasini unutmang"
    ),
    "en": (
        "Format: /schedule DD.MM.YYYY HH:MM | Post text\n\n"
        "Example: /schedule 10.09.2026 09:00 | Don't forget gym clothes on Monday"
    ),
}
_MODULE_DISABLED = {
    "ru": "Модуль автопостинга выключен. Владелец может включить его в /settings.",
    "uz": "Avtoposting moduli o'chirilgan. Egasi uni /settings orqali yoqishi mumkin.",
    "en": "The auto-posting module is off. The owner can turn it on in /settings.",
}
_TIME_IN_PAST = {
    "ru": "Указанное время уже в прошлом — проверьте дату и время.",
    "uz": "Ko'rsatilgan vaqt allaqachon o'tib ketgan — sana va vaqtni tekshiring.",
    "en": "That time is already in the past — please check the date and time.",
}
_CANCEL_USAGE = {
    "ru": "Формат: /schedule_cancel ID (номер поста из /schedule_list)",
    "uz": "Format: /schedule_cancel ID (/schedule_list dagi post raqami)",
    "en": "Format: /schedule_cancel ID (the post number from /schedule_list)",
}
_POST_NOT_FOUND = {
    "ru": "Пост с таким номером не найден в этой группе.",
    "uz": "Bunday raqamli post topilmadi.",
    "en": "No post with that number was found in this group.",
}
_ALREADY_HANDLED = {
    "ru": "Этот пост уже отправлен или отменён.",
    "uz": "Bu post allaqachon yuborilgan yoki bekor qilingan.",
    "en": "This post has already been sent or cancelled.",
}
_ONLY_CREATOR_OR_OWNER = {
    "ru": "Отменить пост может только автор или владелец группы.",
    "uz": "Postni faqat muallifi yoki guruh egasi bekor qila oladi.",
    "en": "Only the post's author or the group owner can cancel it.",
}


@router.message(Command("schedule"))
async def on_schedule(
    message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str
) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(_MODULE_DISABLED.get(language, _MODULE_DISABLED["ru"]))
            return

    usage = _USAGE_HINT.get(language, _USAGE_HINT["ru"])
    if not command.args:
        await message.answer(usage)
        return

    parsed = parse_schedule_args(command.args)
    if parsed is None:
        await message.answer(f"Не получилось разобрать формат.\n\n{usage}")
        return

    if is_in_past(parsed.scheduled_at, datetime.now(parsed.scheduled_at.tzinfo)):
        await message.answer(_TIME_IN_PAST.get(language, _TIME_IN_PAST["ru"]))
        return

    async with get_session() as session:
        post = ScheduledPost(
            group_id=group_id,
            created_by_user_id=db_user_id,
            text=parsed.text,
            scheduled_at=parsed.scheduled_at,
        )
        session.add(post)
        await session.commit()

    await message.answer(format_confirmation(parsed.scheduled_at, language))


@router.message(Command("schedule_list"))
async def on_schedule_list(message: Message, group_id: int, language: str) -> None:
    # Список работает независимо от тумблера — та же логика, что у
    # /digest_preview: полезно увидеть уже запланированные посты, даже если
    # модуль сейчас выключен (например, чтобы решить, включать ли его снова).
    # Если модуль выключен, format_scheduled_list добавит предупреждение —
    # без этого пользователь мог бы решить, что посты уйдут по расписанию,
    # хотя send_due_scheduled_posts (tasks.py) их отменит при выключенном
    # модуле.
    async with get_session() as session:
        module_enabled = await is_module_enabled(session, group_id, MODULE_KEY)
        result = await session.execute(
            select(ScheduledPost)
            .where(ScheduledPost.group_id == group_id, ScheduledPost.status == ScheduledPostStatus.PENDING)
            .order_by(ScheduledPost.scheduled_at.asc())
        )
        posts = list(result.scalars())

    summaries = [ScheduledPostSummary(id=p.id, text=p.text, scheduled_at=p.scheduled_at) for p in posts]
    await message.answer(format_scheduled_list(summaries, language, module_enabled=module_enabled))


@router.message(Command("schedule_cancel"))
async def on_schedule_cancel(
    message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str
) -> None:
    if not command.args or not command.args.strip().isdigit():
        await message.answer(_CANCEL_USAGE.get(language, _CANCEL_USAGE["ru"]))
        return

    post_id = int(command.args.strip())

    async with get_session() as session:
        post = await session.get(ScheduledPost, post_id)
        if post is None or post.group_id != group_id:
            await message.answer(_POST_NOT_FOUND.get(language, _POST_NOT_FOUND["ru"]))
            return

        if post.status != ScheduledPostStatus.PENDING:
            await message.answer(_ALREADY_HANDLED.get(language, _ALREADY_HANDLED["ru"]))
            return

        # Отменить может автор поста ИЛИ владелец группы — как и у /settings
        # (is_group_owner), но не любой участник: в отличие от /homework
        # (публикация сразу видна всем и легко исправляется новым сообщением),
        # отменённый автопост исчезает молча, и это действие должно быть
        # осознанным, а не случайным для постороннего.
        is_creator = post.created_by_user_id == db_user_id
        if not is_creator and not await is_group_owner(session, group_id, message.from_user.id):
            await message.answer(_ONLY_CREATOR_OR_OWNER.get(language, _ONLY_CREATOR_OR_OWNER["ru"]))
            return

        post.status = ScheduledPostStatus.CANCELLED
        await session.commit()

    await message.answer(format_cancelled(post_id, language))
