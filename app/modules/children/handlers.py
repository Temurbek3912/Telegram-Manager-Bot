"""Обработчики регистрации ребёнка.

Сознательное упрощение: /add_child доступен любому участнику группы, без
проверки роли "parent" — в системе пока нет механизма назначения этой роли
(GroupMembership создаётся только для владельца при онбординге, см.
app/modules/onboarding/handlers.py). Родителем считается тот, кто добавил
ребёнка — technically верно для этого продукта: если кто-то посторонний
добавит "ребёнка" от своего имени, увидит его только он сам (parent_user_id
= его собственный db_user_id), это не даёт доступа к чужим данным.
"""
from __future__ import annotations

from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import Child
from app.i18n.translator import Translator
from app.modules.children.states import ChildRegistrationStates
from app.modules.children.validation import is_valid_child_name

router = Router(name="children")


@router.message(Command("add_child"))
async def on_add_child_start(message: Message, state: FSMContext, language: str) -> None:
    t = Translator(language)
    await message.answer(t.get("children.enter_name"))
    await state.set_state(ChildRegistrationStates.entering_name)


@router.message(ChildRegistrationStates.entering_name)
async def on_child_name_entered(message: Message, state: FSMContext, language: str) -> None:
    t = Translator(language)
    raw_name = message.text or ""

    if not is_valid_child_name(raw_name):
        await message.answer(t.get("children.name_too_short"))
        return  # остаёмся в том же состоянии — даём попробовать ещё раз

    name = raw_name.strip()
    await state.update_data(child_name=name)

    builder = InlineKeyboardBuilder()
    builder.button(text=t.get("children.consent_agree"), callback_data="child_consent:agree")
    builder.button(text=t.get("children.consent_decline"), callback_data="child_consent:decline")
    builder.adjust(1)

    await message.answer(t.get("children.consent_text", name=name), reply_markup=builder.as_markup())
    await state.set_state(ChildRegistrationStates.awaiting_consent)


@router.callback_query(ChildRegistrationStates.awaiting_consent, F.data.startswith("child_consent:"))
async def on_child_consent_decision(
    callback: CallbackQuery, state: FSMContext, group_id: int, db_user_id: int, language: str
) -> None:
    t = Translator(language)
    decision = callback.data.split(":", 1)[1]
    data = await state.get_data()
    name = data.get("child_name", "")

    if decision == "agree":
        async with get_session() as session:
            child = Child(
                full_name=name,
                group_id=group_id,
                parent_user_id=db_user_id,
                consent_given_at=datetime.now(timezone.utc),
            )
            session.add(child)
            await session.commit()
        await callback.message.edit_text(t.get("children.registered", name=name))
    else:
        await callback.message.edit_text(t.get("children.declined"))

    await state.clear()
    await callback.answer()


@router.message(Command("my_children"))
async def on_list_my_children(message: Message, group_id: int, db_user_id: int, language: str) -> None:
    t = Translator(language)
    async with get_session() as session:
        result = await session.execute(
            select(Child).where(Child.group_id == group_id, Child.parent_user_id == db_user_id)
        )
        children = list(result.scalars())

    if not children:
        await message.answer(t.get("children.list_empty"))
        return

    lines = [t.get("children.list_title")]
    lines.extend(f"• {child.full_name}" for child in children)
    await message.answer("\n".join(lines))


@router.message(Command("remove_child"))
async def on_remove_child(message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str) -> None:
    """Право на отзыв согласия и удаление данных — прямое продолжение
    принципа из docs/COMPLIANCE.md ("Право на удаление"), примененное уже
    сейчас, а не только когда появится биометрия.
    """
    t = Translator(language)
    if not command.args:
        await message.answer(t.get("children.remove_usage"))
        return

    name = command.args.strip()
    async with get_session() as session:
        result = await session.execute(
            select(Child).where(
                Child.group_id == group_id, Child.parent_user_id == db_user_id, Child.full_name == name
            )
        )
        child = result.scalar_one_or_none()
        if child is None:
            await message.answer(t.get("children.remove_not_found"))
            return
        await session.delete(child)
        await session.commit()

    await message.answer(t.get("children.removed", name=name))
