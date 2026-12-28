"""Два middleware, оба ничего не блокируют и не удаляют — только считают,
поэтому в отличие от ModerationMiddleware/NsfwFilterMiddleware/
QuietHoursMiddleware всегда вызывают handler(event, data) дальше по
цепочке, независимо от результата (тот же принцип, что и в
app/modules/face_search/middleware.py::FaceScanMiddleware).

GroupAnalyticsMessageMiddleware — на dp.message, считает сообщения по
участникам. GroupAnalyticsMembershipMiddleware — на dp.chat_member, считает
входы/выходы. Разные типы апдейтов, поэтому разные middleware, а не один.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import ChatMemberUpdated, Message, TelegramObject
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import GroupMembershipEvent, MemberDailyActivity
from app.db.queries import is_module_enabled
from app.modules.group_analytics import MODULE_KEY
from app.modules.group_analytics.logic import classify_membership_transition
from app.utils.timezone import TASHKENT_TZ


class GroupAnalyticsMessageMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or event.from_user is None:
            return await handler(event, data)

        group_id = data.get("group_id")
        db_user_id = data.get("db_user_id")
        if group_id is None or db_user_id is None:
            return await handler(event, data)

        async with get_session() as session:
            if await is_module_enabled(session, group_id, MODULE_KEY):
                today = datetime.now(TASHKENT_TZ).date()
                result = await session.execute(
                    select(MemberDailyActivity).where(
                        MemberDailyActivity.group_id == group_id,
                        MemberDailyActivity.user_id == db_user_id,
                        MemberDailyActivity.activity_date == today,
                    )
                )
                row = result.scalar_one_or_none()
                if row is None:
                    session.add(
                        MemberDailyActivity(
                            group_id=group_id, user_id=db_user_id, activity_date=today, message_count=1
                        )
                    )
                else:
                    row.message_count += 1
                await session.commit()

        return await handler(event, data)


class GroupAnalyticsMembershipMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, ChatMemberUpdated):
            return await handler(event, data)

        group_id = data.get("group_id")
        if group_id is None:
            return await handler(event, data)

        event_type = classify_membership_transition(event.old_chat_member.status, event.new_chat_member.status)
        if event_type is not None:
            async with get_session() as session:
                if await is_module_enabled(session, group_id, MODULE_KEY):
                    session.add(GroupMembershipEvent(group_id=group_id, event_type=event_type))
                    await session.commit()

        return await handler(event, data)
