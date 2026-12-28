from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.db.base import get_session
from app.db.models import Group
from app.modules.digest.aggregation import format_digest_text
from app.modules.digest.collector import gather_digest_stats

router = Router(name="digest")


@router.message(Command("digest_preview"))
async def on_digest_preview(message: Message, group_id: int, language: str) -> None:
    """Работает независимо от тумблера digest — справочная команда по
    требованию, та же логика, что у /hashtags. Полезна, чтобы решить,
    стоит ли включать автоматическую ежедневную рассылку.
    """
    async with get_session() as session:
        group = await session.get(Group, group_id)
        stats = await gather_digest_stats(session, group)

    await message.answer(format_digest_text(stats, language))
