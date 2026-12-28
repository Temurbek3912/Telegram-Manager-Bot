from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import ModuleSettings
from app.db.queries import group_has_active_subscription, is_group_owner
from app.i18n.translator import Translator
from app.modules import MODULE_REGISTRY, get_module

router = Router(name="settings_toggle")


async def _build_settings_keyboard(session, group_id: int, language: str) -> InlineKeyboardBuilder:
    t = Translator(language)
    result = await session.execute(select(ModuleSettings).where(ModuleSettings.group_id == group_id))
    current = {row.module_key: row.is_enabled for row in result.scalars()}
    has_subscription = await group_has_active_subscription(session, group_id)

    builder = InlineKeyboardBuilder()
    for module in MODULE_REGISTRY:
        is_enabled = current.get(module.key, False)
        name = t.get(module.name_i18n_key)
        if not module.implemented:
            label = f"🔒 {name} {t.get('settings.coming_soon')}"
            builder.button(text=label, callback_data=f"toggle_soon:{module.key}")
        elif module.premium and not is_enabled and not has_subscription:
            # Лочим показ, только пока модуль ВЫКЛЮЧЕН — уже включённый
            # премиум-модуль всегда можно выключить кнопкой ниже без
            # подписки (это не тот же путь: см. on_toggle_module, там
            # проверка только на включение, не на выключение).
            builder.button(text=f"🔒 {name}", callback_data=f"toggle_premium_locked:{module.key}")
        else:
            icon = "🟢" if is_enabled else "⚪️"
            builder.button(text=f"{icon} {name}", callback_data=f"toggle:{module.key}")
    builder.adjust(1)
    return builder


@router.message(Command("settings"))
async def on_settings_command(message: Message, group_id: int, language: str) -> None:
    t = Translator(language)
    async with get_session() as session:
        if not await is_group_owner(session, group_id, message.from_user.id):
            await message.answer(t.get("settings.only_owner"))
            return
        builder = await _build_settings_keyboard(session, group_id, language)
    await message.answer(t.get("settings.title"), reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("toggle_soon:"))
async def on_toggle_soon(callback: CallbackQuery, language: str) -> None:
    # Модуль ещё не реализован (Фаза 2+) — сознательно не даём включить флаг,
    # чтобы владелец не думал, что функция работает, хотя обработчиков нет.
    t = Translator(language)
    await callback.answer(t.get("settings.module_not_ready"), show_alert=True)


@router.callback_query(F.data.startswith("toggle_premium_locked:"))
async def on_toggle_premium_locked(callback: CallbackQuery, language: str) -> None:
    t = Translator(language)
    await callback.answer(t.get("subscription.premium_locked"), show_alert=True)


@router.callback_query(F.data.startswith("toggle:"))
async def on_toggle_module(callback: CallbackQuery, group_id: int, language: str) -> None:
    t = Translator(language)
    module_key = callback.data.split(":", 1)[1]

    async with get_session() as session:
        if not await is_group_owner(session, group_id, callback.from_user.id):
            await callback.answer(t.get("settings.only_owner"), show_alert=True)
            return

        result = await session.execute(
            select(ModuleSettings).where(
                ModuleSettings.group_id == group_id, ModuleSettings.module_key == module_key
            )
        )
        row = result.scalar_one_or_none()
        currently_enabled = bool(row and row.is_enabled)

        module = get_module(module_key)
        if module is not None and module.premium and not currently_enabled:
            # Повторная проверка прямо здесь, а не только в клавиатуре —
            # тот же приём defense-in-depth, что и в attendance/handlers.py
            # (проверка group_id в колбэке, не только на входе в команду):
            # клавиатура уже не должна была отрисовать эту кнопку как
            # обычный "toggle:", но не полагаемся на то, что раз кнопка
            # дошла до колбэка, значит она безопасна.
            if not await group_has_active_subscription(session, group_id):
                await callback.answer(t.get("subscription.premium_locked"), show_alert=True)
                return

        if row is None:
            row = ModuleSettings(group_id=group_id, module_key=module_key, is_enabled=True)
            session.add(row)
        else:
            row.is_enabled = not row.is_enabled
        await session.commit()
        new_state = row.is_enabled

        builder = await _build_settings_keyboard(session, group_id, language)

    module_name = t.get(get_module(module_key).name_i18n_key)
    state_text = t.get("settings.state_on" if new_state else "settings.state_off")
    await callback.message.edit_text(t.get("settings.title"), reply_markup=builder.as_markup())
    await callback.answer(t.get("settings.updated", module_name=module_name, state=state_text))
