"""/subscribe — статус подписки группы, доступен всем.
/grant_subscription — ручная активация/продление, только для суперадмина
бота (app.config.Settings.superadmin_ids). Это НЕ owner группы в БД — тот
управляет модулями через /settings, но не своим собственным биллингом,
иначе платный тумблер решал бы себе сам, кто платит.
"""
from __future__ import annotations

from datetime import datetime, timezone

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy import select

from app.config import get_settings
from app.db.base import get_session
from app.db.models import Subscription, SubscriptionStatus
from app.db.queries import group_has_active_subscription
from app.i18n.translator import Translator
from app.modules.subscriptions.logic import compute_new_expiry, days_remaining
from app.modules.subscriptions.parsing import parse_grant_days

router = Router(name="subscriptions")


@router.message(Command("subscribe"))
async def on_subscribe_status(message: Message, group_id: int, language: str) -> None:
    t = Translator(language)
    now = datetime.now(timezone.utc)

    async with get_session() as session:
        is_active = await group_has_active_subscription(session, group_id)
        if not is_active:
            await message.answer(t.get("subscription.status_inactive"))
            return

        result = await session.execute(select(Subscription).where(Subscription.group_id == group_id))
        subscription = result.scalar_one()  # is_active=True гарантирует, что строка есть

    await message.answer(
        t.get(
            "subscription.status_active",
            expires_at=subscription.expires_at.strftime("%d.%m.%Y"),
            days=days_remaining(subscription.expires_at, now),
        )
    )


@router.message(Command("grant_subscription"))
async def on_grant_subscription(
    message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str
) -> None:
    t = Translator(language)
    settings = get_settings()

    if message.from_user.id not in settings.superadmin_ids:
        await message.answer(t.get("subscription.grant_not_superadmin"))
        return

    days = parse_grant_days(command.args or "")
    if days is None:
        await message.answer(t.get("subscription.grant_usage"))
        return

    now = datetime.now(timezone.utc)

    async with get_session() as session:
        result = await session.execute(select(Subscription).where(Subscription.group_id == group_id))
        subscription = result.scalar_one_or_none()
        current_expiry = subscription.expires_at if subscription else None
        new_expiry = compute_new_expiry(current_expiry, days, now)

        if subscription is None:
            subscription = Subscription(
                group_id=group_id, expires_at=new_expiry, activated_by_user_id=db_user_id
            )
            session.add(subscription)
        else:
            subscription.expires_at = new_expiry
            subscription.activated_by_user_id = db_user_id
            subscription.status = SubscriptionStatus.ACTIVE  # переактивирует, если была CANCELLED
        await session.commit()

    await message.answer(t.get("subscription.grant_success", expires_at=new_expiry.strftime("%d.%m.%Y")))
