"""Обработчики /promote, /demote, /warn, /warnings, /warnings_reset, /mute,
/unmute, /ban, /unban.

Все команды нацеливания на участника работают ТОЛЬКО через reply на его
сообщение — не через @username или ID в аргументах. Это сознательное
упрощение: Telegram Bot API не даёт надёжно резолвить произвольный
@username в user_id без предварительного контакта этого пользователя с
ботом, а reply работает всегда и однозначно. Тот же выбор сделан во всех
сравнимых ботах (Rose Bot, Group Help). Если понадобится targeting по ID —
легко добавить вторым способом позже, не переписывая существующий.

/unmute и /unban не пишут строку в ModerationEvent: в enum ModerationAction
нет значений "unmute"/"unban", а подделывать снятие ограничения через
существующие значения (warn/mute/kick/ban) исказило бы историю нарушений.
Снятие ограничения — чисто Telegram-side операция, история нужна только для
самих нарушений.
"""
from __future__ import annotations

from datetime import datetime, timezone

from aiogram import Bot, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import ChatPermissions, Message
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_session
from app.db.models import GroupMembership, ModerationAction, ModerationEvent, User, UserRole
from app.db.queries import get_member_role, get_or_create_user, is_group_owner, is_module_enabled
from app.modules.mod_actions import MODULE_KEY
from app.modules.mod_actions.formatting import (
    format_already_moderator,
    format_auto_mute_notice,
    format_ban_confirmation,
    format_cannot_target_self,
    format_demoted,
    format_invalid_duration,
    format_module_disabled,
    format_mute_confirmation,
    format_not_an_admin,
    format_not_moderator,
    format_only_owner,
    format_promoted,
    format_rank_too_low,
    format_reply_required,
    format_unban_confirmation,
    format_unmute_confirmation,
    format_warn_confirmation,
    format_warnings_reset,
    format_warnings_summary,
)
from app.modules.mod_actions.parsing import DEFAULT_MUTE_DURATION, parse_duration
from app.modules.mod_actions.permissions import (
    DEFAULT_WARN_THRESHOLD,
    can_moderate,
    is_moderator_role,
    should_auto_mute,
)

router = Router(name=MODULE_KEY)

# Полный набор permission-полей ChatPermissions намеренно перечислен явно и
# для mute, и для unmute (а не просто can_send_messages=False/True): начиная
# с Bot API 6.5 у текста и у медиа-типов отдельные флаги, и мьют только
# текста при этом молча оставлял бы возможность заспамить фото/видео —
# ровно та дыра, которую этот модуль должен закрывать.
_MUTE_PERMISSIONS = ChatPermissions(
    can_send_messages=False,
    can_send_audios=False,
    can_send_documents=False,
    can_send_photos=False,
    can_send_videos=False,
    can_send_video_notes=False,
    can_send_voice_notes=False,
    can_send_polls=False,
    can_send_other_messages=False,
    can_add_web_page_previews=False,
)

_UNMUTE_PERMISSIONS = ChatPermissions(
    can_send_messages=True,
    can_send_audios=True,
    can_send_documents=True,
    can_send_photos=True,
    can_send_videos=True,
    can_send_video_notes=True,
    can_send_voice_notes=True,
    can_send_polls=True,
    can_send_other_messages=True,
    can_add_web_page_previews=True,
)


async def _authorize_action(
    session: AsyncSession, message: Message, group_id: int, language: str, *, check_rank: bool = True
):
    """Общие проверки для warn/mute/ban/unmute/unban/warnings_reset: ответ на
    сообщение цели, права модератора у автора, цель — не сам автор, ранг
    цели ниже автора. При первом провале сама отвечает пользователю и
    возвращает None — вызывающему остаётся `if target is None: return`.
    """
    if message.reply_to_message is None or message.reply_to_message.from_user is None:
        await message.answer(format_reply_required(language))
        return None

    actor_role = await get_member_role(session, group_id, message.from_user.id)
    if not is_moderator_role(actor_role):
        await message.answer(format_not_moderator(language))
        return None

    target_tg = message.reply_to_message.from_user
    if target_tg.id == message.from_user.id:
        await message.answer(format_cannot_target_self(language))
        return None

    if check_rank:
        target_role = await get_member_role(session, group_id, target_tg.id)
        if not can_moderate(actor_role, target_role):
            await message.answer(format_rank_too_low(language))
            return None

    return target_tg


@router.message(Command("promote"))
async def on_promote(message: Message, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        if message.reply_to_message is None or message.reply_to_message.from_user is None:
            await message.answer(format_reply_required(language))
            return
        if not await is_group_owner(session, group_id, message.from_user.id):
            await message.answer(format_only_owner(language))
            return

        target_tg = message.reply_to_message.from_user
        if target_tg.id == message.from_user.id:
            await message.answer(format_cannot_target_self(language))
            return

        target_user = await get_or_create_user(session, target_tg.id, target_tg.full_name or str(target_tg.id))
        result = await session.execute(
            select(GroupMembership).where(
                GroupMembership.group_id == group_id, GroupMembership.user_id == target_user.id
            )
        )
        membership = result.scalar_one_or_none()
        if membership is not None and membership.role in (UserRole.OWNER, UserRole.ADMIN):
            await message.answer(format_already_moderator(target_tg.full_name, language))
            return

        if membership is None:
            session.add(GroupMembership(group_id=group_id, user_id=target_user.id, role=UserRole.ADMIN))
        else:
            membership.role = UserRole.ADMIN
        await session.commit()

    await message.answer(format_promoted(target_tg.full_name, language))


@router.message(Command("demote"))
async def on_demote(message: Message, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        if message.reply_to_message is None or message.reply_to_message.from_user is None:
            await message.answer(format_reply_required(language))
            return
        if not await is_group_owner(session, group_id, message.from_user.id):
            await message.answer(format_only_owner(language))
            return

        target_tg = message.reply_to_message.from_user
        if target_tg.id == message.from_user.id:
            await message.answer(format_cannot_target_self(language))
            return

        result = await session.execute(
            select(GroupMembership)
            .join(User, User.id == GroupMembership.user_id)
            .where(GroupMembership.group_id == group_id, User.telegram_user_id == target_tg.id)
        )
        membership = result.scalar_one_or_none()
        if membership is None or membership.role != UserRole.ADMIN:
            # OWNER сюда тоже попадает (role != ADMIN) — снять роль владельца
            # не задача этой команды, у группы всегда должен быть ровно один
            # OWNER, назначенный при /start.
            await message.answer(format_not_an_admin(target_tg.full_name, language))
            return

        await session.delete(membership)
        await session.commit()

    await message.answer(format_demoted(target_tg.full_name, language))


@router.message(Command("warn"))
async def on_warn(
    message: Message, command: CommandObject, bot: Bot, group_id: int, db_user_id: int, language: str
) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        target_tg = await _authorize_action(session, message, group_id, language)
        if target_tg is None:
            return

        target_user = await get_or_create_user(session, target_tg.id, target_tg.full_name or str(target_tg.id))
        reason = command.args.strip() if command.args else None

        session.add(
            ModerationEvent(
                group_id=group_id,
                target_user_id=target_user.id,
                actor_user_id=db_user_id,
                action=ModerationAction.WARN,
                reason=reason,
            )
        )
        await session.flush()

        count_result = await session.execute(
            select(func.count())
            .select_from(ModerationEvent)
            .where(
                ModerationEvent.group_id == group_id,
                ModerationEvent.target_user_id == target_user.id,
                ModerationEvent.action == ModerationAction.WARN,
            )
        )
        warn_count = count_result.scalar_one()
        await session.commit()

    await message.answer(format_warn_confirmation(target_tg.full_name, warn_count, DEFAULT_WARN_THRESHOLD, language))

    if should_auto_mute(warn_count, DEFAULT_WARN_THRESHOLD):
        until = datetime.now(timezone.utc) + DEFAULT_MUTE_DURATION
        await bot.restrict_chat_member(
            chat_id=message.chat.id, user_id=target_tg.id, permissions=_MUTE_PERMISSIONS, until_date=until
        )
        async with get_session() as session:
            target_user = await get_or_create_user(session, target_tg.id, target_tg.full_name or str(target_tg.id))
            session.add(
                ModerationEvent(
                    group_id=group_id,
                    target_user_id=target_user.id,
                    actor_user_id=None,  # авто-эскалация — решение системы по правилу, не конкретного модератора
                    action=ModerationAction.MUTE,
                    reason=f"auto: {warn_count}/{DEFAULT_WARN_THRESHOLD} предупреждений",
                )
            )
            await session.commit()
        await message.answer(format_auto_mute_notice(target_tg.full_name, DEFAULT_MUTE_DURATION, language))


@router.message(Command("warnings"))
async def on_warnings(message: Message, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        if message.reply_to_message is None or message.reply_to_message.from_user is None:
            await message.answer(format_reply_required(language))
            return

        actor_role = await get_member_role(session, group_id, message.from_user.id)
        if not is_moderator_role(actor_role):
            await message.answer(format_not_moderator(language))
            return

        target_tg = message.reply_to_message.from_user
        count_result = await session.execute(
            select(func.count())
            .select_from(ModerationEvent)
            .join(User, User.id == ModerationEvent.target_user_id)
            .where(
                ModerationEvent.group_id == group_id,
                User.telegram_user_id == target_tg.id,
                ModerationEvent.action == ModerationAction.WARN,
            )
        )
        count = count_result.scalar_one()

    await message.answer(format_warnings_summary(target_tg.full_name, count, language))


@router.message(Command("warnings_reset"))
async def on_warnings_reset(message: Message, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        target_tg = await _authorize_action(session, message, group_id, language)
        if target_tg is None:
            return

        target_result = await session.execute(select(User).where(User.telegram_user_id == target_tg.id))
        target_user = target_result.scalar_one_or_none()
        if target_user is not None:
            await session.execute(
                delete(ModerationEvent).where(
                    ModerationEvent.group_id == group_id,
                    ModerationEvent.target_user_id == target_user.id,
                    ModerationEvent.action == ModerationAction.WARN,
                )
            )
            await session.commit()

    await message.answer(format_warnings_reset(target_tg.full_name, language))


@router.message(Command("mute"))
async def on_mute(
    message: Message, command: CommandObject, bot: Bot, group_id: int, db_user_id: int, language: str
) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        target_tg = await _authorize_action(session, message, group_id, language)
        if target_tg is None:
            return

        if command.args:
            duration = parse_duration(command.args)
            if duration is None:
                await message.answer(format_invalid_duration(language))
                return
        else:
            duration = DEFAULT_MUTE_DURATION

        target_user = await get_or_create_user(session, target_tg.id, target_tg.full_name or str(target_tg.id))
        session.add(
            ModerationEvent(
                group_id=group_id,
                target_user_id=target_user.id,
                actor_user_id=db_user_id,
                action=ModerationAction.MUTE,
                reason=None,
            )
        )
        await session.commit()

    until = datetime.now(timezone.utc) + duration
    await bot.restrict_chat_member(
        chat_id=message.chat.id, user_id=target_tg.id, permissions=_MUTE_PERMISSIONS, until_date=until
    )
    await message.answer(format_mute_confirmation(target_tg.full_name, duration, language))


@router.message(Command("unmute"))
async def on_unmute(message: Message, bot: Bot, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        target_tg = await _authorize_action(session, message, group_id, language)
        if target_tg is None:
            return

    await bot.restrict_chat_member(chat_id=message.chat.id, user_id=target_tg.id, permissions=_UNMUTE_PERMISSIONS)
    await message.answer(format_unmute_confirmation(target_tg.full_name, language))


@router.message(Command("ban"))
async def on_ban(
    message: Message, command: CommandObject, bot: Bot, group_id: int, db_user_id: int, language: str
) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        target_tg = await _authorize_action(session, message, group_id, language)
        if target_tg is None:
            return

        target_user = await get_or_create_user(session, target_tg.id, target_tg.full_name or str(target_tg.id))
        reason = command.args.strip() if command.args else None
        session.add(
            ModerationEvent(
                group_id=group_id,
                target_user_id=target_user.id,
                actor_user_id=db_user_id,
                action=ModerationAction.BAN,
                reason=reason,
            )
        )
        await session.commit()

    await bot.ban_chat_member(chat_id=message.chat.id, user_id=target_tg.id)
    await message.answer(format_ban_confirmation(target_tg.full_name, language))


@router.message(Command("unban"))
async def on_unban(message: Message, bot: Bot, group_id: int, language: str) -> None:
    # Цель уже не в группе, поэтому reply на её старое сообщение — обычно
    # единственный практический способ её опознать; can_moderate против
    # target_role=None (см. permissions.py) в этом случае всегда пропускает,
    # что и требуется — забаненного давно разжаловали бы, будь у бота
    # такая концепция.
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        target_tg = await _authorize_action(session, message, group_id, language)
        if target_tg is None:
            return

    await bot.unban_chat_member(chat_id=message.chat.id, user_id=target_tg.id, only_if_banned=True)
    await message.answer(format_unban_confirmation(target_tg.full_name, language))
