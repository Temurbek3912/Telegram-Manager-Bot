from __future__ import annotations

from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import Homework
from app.db.queries import is_module_enabled
from app.i18n.translator import Translator
from app.modules.homework import MODULE_KEY
from app.modules.homework.formatting import format_homework_post
from app.modules.homework.parsing import parse_homework_args

router = Router(name=MODULE_KEY)


@router.message(Command("homework"))
async def on_post_homework(message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str) -> None:
    t = Translator(language)

    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(t.get("homework.module_disabled"))
            return

    if not command.args:
        await message.answer(t.get("homework.usage"))
        return

    parsed = parse_homework_args(command.args)
    if parsed is None:
        await message.answer(f"{t.get('homework.parse_failed')}\n\n{t.get('homework.usage')}")
        return

    if parsed.deadline <= datetime.now(parsed.deadline.tzinfo):
        await message.answer(t.get("homework.deadline_past"))
        return

    async with get_session() as session:
        homework = Homework(
            group_id=group_id,
            created_by_user_id=db_user_id,
            title=parsed.title,
            description=parsed.description,
            deadline=parsed.deadline,
        )
        session.add(homework)
        await session.commit()

    text = format_homework_post(parsed.title, parsed.description, parsed.deadline, language)
    await message.answer(text)


@router.message(Command("homework_list"))
async def on_list_homework(message: Message, group_id: int, language: str) -> None:
    now = datetime.now(timezone.utc)
    async with get_session() as session:
        result = await session.execute(
            select(Homework)
            .where(Homework.group_id == group_id, Homework.deadline > now)
            .order_by(Homework.deadline.asc())
        )
        upcoming = list(result.scalars())

    if not upcoming:
        empty = {
            "ru": "Актуальных домашних заданий нет.",
            "uz": "Hozircha topshiriq yo'q.",
            "en": "No current homework assignments.",
        }
        await message.answer(empty.get(language, empty["ru"]))
        return

    headers = {"ru": "📚 Актуальные задания:", "uz": "📚 Joriy vazifalar:", "en": "📚 Current assignments:"}
    lines = [headers.get(language, headers["ru"])]
    for hw in upcoming:
        lines.append(f"• {hw.title} — до {hw.deadline.strftime('%d.%m.%Y %H:%M')}")
    await message.answer("\n".join(lines))
