"""Общие запросы, используемые из нескольких модулей и из middleware.

Вынесены сюда, а не продублированы в onboarding/handlers.py и middlewares.py,
чтобы логика "как определить группу/пользователя по апдейту Telegram" жила
в одном месте.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Group, GroupMembership, ModuleSettings, Subscription, SubscriptionStatus, User, UserRole
from app.modules import get_module


async def get_or_create_group(session: AsyncSession, telegram_chat_id: int, title: str) -> Group:
    result = await session.execute(select(Group).where(Group.telegram_chat_id == telegram_chat_id))
    group = result.scalar_one_or_none()
    if group is None:
        group = Group(telegram_chat_id=telegram_chat_id, title=title)
        session.add(group)
        await session.flush()  # получаем group.id, не дожидаясь commit
    return group


async def get_or_create_user(session: AsyncSession, telegram_user_id: int, full_name: str) -> User:
    result = await session.execute(select(User).where(User.telegram_user_id == telegram_user_id))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(telegram_user_id=telegram_user_id, full_name=full_name)
        session.add(user)
        await session.flush()
    return user


async def is_module_enabled(session: AsyncSession, group_id: int, module_key: str) -> bool:
    result = await session.execute(
        select(ModuleSettings).where(
            ModuleSettings.group_id == group_id, ModuleSettings.module_key == module_key
        )
    )
    row = result.scalar_one_or_none()
    if not (row and row.is_enabled):
        return False

    # Премиум-модуль без активной подписки считается выключенным СРАЗУ, не
    # дожидаясь ежедневной Celery-задачи disable_lapsed_premium_modules
    # (03:00) — она лишь наводит порядок в БД и уведомляет группу. Без этой
    # проверки face_search продолжал бы сканировать лица до ~24 часов после
    # истечения подписки. Единственная точка проверки для ВСЕХ потребителей
    # (middleware, handlers, tasks) — тот же fail-closed принцип, что у
    # compliance_confirmed() в face_search/consent.py.
    module = get_module(module_key)
    if module is not None and module.premium:
        return await group_has_active_subscription(session, group_id)
    return True


async def is_group_owner(session: AsyncSession, group_id: int, telegram_user_id: int) -> bool:
    """Раньше эта проверка была скопирована как приватная функция внутри
    settings_toggle/handlers.py. С появлением второго модуля (autopost),
    которому тоже нужно различать владельца группы (отмена чужого
    отложенного поста), копия стала бы дублем — вынесено сюда по тому же
    принципу, что и is_module_enabled выше.
    """
    result = await session.execute(
        select(GroupMembership)
        .join(User, User.id == GroupMembership.user_id)
        .where(
            GroupMembership.group_id == group_id,
            User.telegram_user_id == telegram_user_id,
            GroupMembership.role == UserRole.OWNER,
        )
    )
    return result.scalar_one_or_none() is not None


async def get_member_role(session: AsyncSession, group_id: int, telegram_user_id: int) -> UserRole | None:
    """None означает "не состоит в группе с явной ролью" — либо реальный
    рядовой участник, который никогда не проходил через /promote, либо
    человек, вышедший из группы. app/modules/mod_actions/permissions.py
    трактует None как ранг ниже любой настоящей роли (см. can_moderate)."""
    result = await session.execute(
        select(GroupMembership.role)
        .join(User, User.id == GroupMembership.user_id)
        .where(GroupMembership.group_id == group_id, User.telegram_user_id == telegram_user_id)
    )
    return result.scalar_one_or_none()


async def group_has_active_subscription(session: AsyncSession, group_id: int) -> bool:
    """Живая проверка, не кешируемая — тот же приём, что и у
    group_biometric_consent_complete в face_search/consent.py: "истекла"
    не хранится отдельным полем, а считается прямо здесь по expires_at, см.
    docstring SubscriptionStatus в app/db/models.py. Используется и
    settings_toggle (нельзя включить премиум-модуль без подписки), и самим
    app/modules/subscriptions/ (что показать в /subscribe)."""
    result = await session.execute(select(Subscription).where(Subscription.group_id == group_id))
    subscription = result.scalar_one_or_none()
    if subscription is None or subscription.status != SubscriptionStatus.ACTIVE:
        return False
    return subscription.expires_at > datetime.now(timezone.utc)
