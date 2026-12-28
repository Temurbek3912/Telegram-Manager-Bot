from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from app.db.base import get_session
from app.db.models import Group
from app.db.queries import is_group_owner, is_module_enabled
from app.modules.quiet_hours import MODULE_KEY
from app.modules.quiet_hours.formatting import (
    format_invalid_quiet_hours,
    format_module_disabled,
    format_only_owner,
    format_quiet_hours_set,
)
from app.modules.quiet_hours.parsing import parse_quiet_hours_args

router = Router(name=MODULE_KEY)


@router.message(Command("quiet_hours"))
async def on_quiet_hours(message: Message, command: CommandObject, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        if not await is_group_owner(session, group_id, message.from_user.id):
            await message.answer(format_only_owner(language))
            return

        if not command.args:
            await message.answer(format_invalid_quiet_hours(language))
            return

        parsed = parse_quiet_hours_args(command.args)
        if parsed is None:
            await message.answer(format_invalid_quiet_hours(language))
            return

        group = await session.get(Group, group_id)
        group.quiet_hours_start = parsed.start
        group.quiet_hours_end = parsed.end
        await session.commit()

    await message.answer(format_quiet_hours_set(parsed.start, parsed.end, language))
