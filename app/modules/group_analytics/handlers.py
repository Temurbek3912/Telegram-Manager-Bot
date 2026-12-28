from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import GroupMembershipEvent, MemberDailyActivity, User
from app.db.queries import get_member_role, is_module_enabled
from app.modules.group_analytics import MODULE_KEY
from app.modules.group_analytics.formatting import (
    format_analytics_summary,
    format_module_disabled,
    format_no_data,
    format_only_moderators,
)
from app.modules.group_analytics.logic import net_membership_change, rank_top_active, total_and_average
from app.utils.timezone import TASHKENT_TZ

router = Router(name=MODULE_KEY)

# Владелец/админ — та же логика "кто видит агрегированные данные об
# участниках", что и в mod_actions, объявлена здесь заново, а не
# импортирована — тот же выбор, что и в app/modules/notes/handlers.py
# (два разных по смыслу правила, которые сейчас совпадают по значению, не
# повод их связывать зависимостью между модулями).
_MODERATOR_ROLES = ("owner", "admin")

_PERIOD_DAYS = 7  # фиксировано в MVP — период настраиваемым аргументом команды можно сделать позже, если попросят


@router.message(Command("analytics"))
async def on_analytics(message: Message, bot: Bot, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        role = await get_member_role(session, group_id, message.from_user.id)
        if role not in _MODERATOR_ROLES:
            await message.answer(format_only_moderators(language))
            return

        since = datetime.now(TASHKENT_TZ) - timedelta(days=_PERIOD_DAYS)
        since_date = since.date()

        events_result = await session.execute(
            select(GroupMembershipEvent.event_type).where(
                GroupMembershipEvent.group_id == group_id, GroupMembershipEvent.occurred_at >= since
            )
        )
        net_change = net_membership_change(list(events_result.scalars()))

        activity_result = await session.execute(
            select(MemberDailyActivity.user_id, MemberDailyActivity.activity_date, MemberDailyActivity.message_count)
            .where(MemberDailyActivity.group_id == group_id, MemberDailyActivity.activity_date >= since_date)
        )
        rows = activity_result.all()

        daily_totals: dict = defaultdict(int)
        per_user_totals: dict[int, int] = defaultdict(int)
        for user_id, activity_date, count in rows:
            daily_totals[activity_date] += count
            per_user_totals[user_id] += count

        top_active_named: list[tuple[str, int]] = []
        if per_user_totals:
            names_result = await session.execute(select(User.id, User.full_name).where(User.id.in_(per_user_totals)))
            names = dict(names_result.all())
            top_by_id = rank_top_active({str(uid): count for uid, count in per_user_totals.items()}, limit=5)
            top_active_named = [(names.get(int(uid), uid), count) for uid, count in top_by_id]

    total_messages, average_per_day = total_and_average(list(daily_totals.values()))

    if not rows and net_change == 0:
        # Модуль явно включён (проверка прошла выше), но ни одного события
        # за период — почти наверняка его только что активировали. Явное
        # "данных пока нет" честнее, чем молчаливые нули по всем полям,
        # которые выглядели бы как баг, а не как "рано спрашивать".
        await message.answer(format_no_data(_PERIOD_DAYS, language))
        return

    # Текущее число участников — актуальный live-счётчик от самого Telegram
    # (getChatMemberCount), а не что-то восстановленное из наших событий:
    # свой журнал даёт только ИЗМЕНЕНИЕ за период, не абсолютное число —
    # если бот был выключен/недоступен какое-то время, событий могло не
    # хватать, а у Telegram счётчик всегда актуален независимо от этого.
    current_members = await bot.get_chat_member_count(message.chat.id)

    await message.answer(
        format_analytics_summary(
            current_members=current_members,
            net_change=net_change,
            period_days=_PERIOD_DAYS,
            total_messages=total_messages,
            average_per_day=average_per_day,
            top_active=top_active_named,
            language=language,
        )
    )
