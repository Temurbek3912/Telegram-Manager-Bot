"""Обработчики мастера онбординга.

Упрощение, которое сознательно принято для MVP: FSM-состояние в aiogram по
умолчанию ключуется по (chat_id, user_id). Для группового чата это значит,
что мастер продолжает диалог с тем же человеком, который его начал (обычно —
кто добавил бота). Это нормально для Фазы 1; если в будущем понадобится,
чтобы любой админ мог перехватить мастер, состояние нужно будет переключить
на ключ по chat_id без user_id — это локальное изменение конфигурации
storage, а не переписывание логики.
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import ChatMemberUpdated, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import Group, GroupMembership, ModuleSettings, Organization, OrganizationType, UserRole
from app.db.queries import get_or_create_group, get_or_create_user, is_group_owner
from app.i18n.translator import Translator
from app.modules.onboarding.states import OnboardingStates

router = Router(name="onboarding")

_INITIAL_MODULE_CHOICES = ["media_antifraud", "auto_hashtag"]


@router.my_chat_member(F.new_chat_member.status.in_(["member", "administrator"]))
async def on_bot_added_to_group(event: ChatMemberUpdated, state: FSMContext) -> None:
    """Срабатывает, когда бота добавили в группу или повысили до админа."""
    async with get_session() as session:
        group = await get_or_create_group(session, event.chat.id, event.chat.title or "Без названия")
        if group.onboarding_completed:
            t = Translator(group.default_language)
            await event.bot.send_message(event.chat.id, t.get("onboarding.already_configured"))
            return

        inviter = await get_or_create_user(
            session, event.from_user.id, event.from_user.full_name or str(event.from_user.id)
        )
        # Тот, кто добавил бота, становится владельцем — можно будет передать
        # роль другому человеку командой в Фазе 2, сейчас этого функционала нет.
        membership_result = await session.execute(
            select(GroupMembership).where(
                GroupMembership.group_id == group.id, GroupMembership.user_id == inviter.id
            )
        )
        if membership_result.scalar_one_or_none() is None:
            session.add(GroupMembership(group_id=group.id, user_id=inviter.id, role=UserRole.OWNER))
        await session.commit()

    builder = InlineKeyboardBuilder()
    builder.button(text="Русский", callback_data="onboard_lang:ru")
    builder.button(text="O'zbekcha", callback_data="onboard_lang:uz")
    builder.button(text="English", callback_data="onboard_lang:en")
    builder.adjust(3)

    t = Translator("ru")
    await event.bot.send_message(event.chat.id, t.get("onboarding.welcome"), reply_markup=builder.as_markup())
    await event.bot.send_message(event.chat.id, t.get("onboarding.choose_language"))
    await state.set_state(OnboardingStates.choosing_language)


@router.callback_query(OnboardingStates.choosing_language, F.data.startswith("onboard_lang:"))
async def on_language_chosen(callback: CallbackQuery, state: FSMContext, group_id: int) -> None:
    language = callback.data.split(":", 1)[1]
    async with get_session() as session:
        group = await session.get(Group, group_id)
        group.default_language = language
        await session.commit()

    t = Translator(language)
    builder = InlineKeyboardBuilder()
    for org_type in OrganizationType:
        if org_type is OrganizationType.OTHER:
            continue
        builder.button(text=t.get(f"org_type.{org_type.value}"), callback_data=f"onboard_org:{org_type.value}")
    builder.adjust(2)

    await callback.message.edit_text(t.get("onboarding.choose_org_type"), reply_markup=builder.as_markup())
    await state.update_data(language=language)
    await state.set_state(OnboardingStates.choosing_org_type)
    await callback.answer()


@router.callback_query(OnboardingStates.choosing_org_type, F.data.startswith("onboard_org:"))
async def on_org_type_chosen(callback: CallbackQuery, state: FSMContext, group_id: int) -> None:
    org_type = OrganizationType(callback.data.split(":", 1)[1])
    data = await state.get_data()
    language = data.get("language", "ru")

    async with get_session() as session:
        group = await session.get(Group, group_id)
        organization = Organization(name=group.title, org_type=org_type)
        session.add(organization)
        await session.flush()
        group.organization_id = organization.id
        await session.commit()

    t = Translator(language)
    builder = _initial_modules_keyboard(t, selected=set())
    await callback.message.edit_text(t.get("onboarding.choose_modules"), reply_markup=builder.as_markup())
    await state.update_data(selected_modules=[])
    await state.set_state(OnboardingStates.choosing_initial_modules)
    await callback.answer()


def _initial_modules_keyboard(t: Translator, selected: set[str]) -> InlineKeyboardBuilder:
    builder = InlineKeyboardBuilder()
    for key in _INITIAL_MODULE_CHOICES:
        icon = "🟢" if key in selected else "⚪️"
        builder.button(text=f"{icon} {t.get(f'module.{key}.name')}", callback_data=f"onboard_mod:{key}")
    builder.button(text="✅ Готово", callback_data="onboard_mod_done")
    builder.adjust(1)
    return builder


@router.callback_query(OnboardingStates.choosing_initial_modules, F.data.startswith("onboard_mod:"))
async def on_module_toggled(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":", 1)[1]
    data = await state.get_data()
    language = data.get("language", "ru")
    selected = set(data.get("selected_modules", []))
    selected.symmetric_difference_update({key})
    await state.update_data(selected_modules=list(selected))

    t = Translator(language)
    builder = _initial_modules_keyboard(t, selected)
    await callback.message.edit_reply_markup(reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(OnboardingStates.choosing_initial_modules, F.data == "onboard_mod_done")
async def on_modules_confirmed(callback: CallbackQuery, state: FSMContext, group_id: int) -> None:
    data = await state.get_data()
    language = data.get("language", "ru")
    selected = data.get("selected_modules", [])

    async with get_session() as session:
        for key in selected:
            session.add(ModuleSettings(group_id=group_id, module_key=key, is_enabled=True))
        group = await session.get(Group, group_id)
        group.onboarding_completed = True
        await session.commit()

    t = Translator(language)
    await callback.message.edit_text(t.get("onboarding.done"))
    await state.clear()
    await callback.answer()


_PRIVATE_START_TEXT = {
    "ru": (
        "Этот бот работает внутри групп (сад/школа/вуз/компания). "
        "Добавьте меня в нужную группу и назначьте администратором — "
        "настройка начнётся автоматически."
    ),
    "uz": (
        "Bu bot guruhlar ichida ishlaydi (bog'cha/maktab/universitet/kompaniya). "
        "Meni kerakli guruhga qo'shing va administrator qiling — "
        "sozlash avtomatik boshlanadi."
    ),
    "en": (
        "This bot works inside groups (kindergarten/school/university/company). "
        "Add me to the group you need and make me an admin \u2014 "
        "setup will start automatically."
    ),
}


@router.message(Command("start"))
async def on_start_in_private(message: Message) -> None:
    """/start в личке с ботом — просто объясняем, что бот работает в группах.
    Группы тут нет, значит нет и сохранённого group.default_language — из
    доступного берём language_code клиента Telegram как грубую подсказку,
    это тот же приём, что уже используется для выбора словаря антимата
    (moderation/middleware.py)."""
    if message.chat.type == "private":
        code = (message.from_user.language_code or "")[:2] if message.from_user else ""
        language = code if code in _PRIVATE_START_TEXT else "ru"
        await message.answer(_PRIVATE_START_TEXT[language])


_LANGUAGE_COMMAND_PROMPT = {
    "ru": "На каком языке вам удобнее работать с ботом?",
    "uz": "Botdan qaysi tilda foydalanish qulayroq?",
    "en": "Which language would you like to use with the bot?",
}
_LANGUAGE_CHANGED_CONFIRM = {
    "ru": "Готово, язык группы — русский.",
    "uz": "Tayyor, guruh tili — o'zbekcha.",
    "en": "Done, the group's language is now English.",
}
_ONLY_OWNER = {
    "ru": "Изменять язык может только владелец бота в этой группе.",
    "uz": "Tilni faqat shu guruhdagi bot egasi o'zgartira oladi.",
    "en": "Only this group's bot owner can change the language.",
}


@router.message(Command("language"))
async def on_language_command(message: Message, group_id: int, language: str) -> None:
    """Единственный способ сменить язык раньше — одноразовый мастер
    онбординга (`onboard_lang:`), а после `onboarding_completed=True` он
    больше не показывается. Группам, настроенным до появления английского,
    иначе неоткуда было бы узнать, что теперь есть третий вариант."""
    async with get_session() as session:
        if not await is_group_owner(session, group_id, message.from_user.id):
            await message.answer(_ONLY_OWNER.get(language, _ONLY_OWNER["ru"]))
            return

    builder = InlineKeyboardBuilder()
    builder.button(text="Русский", callback_data="change_lang:ru")
    builder.button(text="O'zbekcha", callback_data="change_lang:uz")
    builder.button(text="English", callback_data="change_lang:en")
    builder.adjust(3)
    await message.answer(_LANGUAGE_COMMAND_PROMPT.get(language, _LANGUAGE_COMMAND_PROMPT["ru"]), reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("change_lang:"))
async def on_language_command_chosen(callback: CallbackQuery, group_id: int, language: str) -> None:
    # Повторная проверка владельца прямо в колбэке, а не только при входе в
    # команду — тот же приём, что в settings_toggle/handlers.py: сообщение с
    # кнопками видят все в группе, а не только тот, кто вызвал /language.
    async with get_session() as session:
        if not await is_group_owner(session, group_id, callback.from_user.id):
            await callback.answer(_ONLY_OWNER.get(language, _ONLY_OWNER["ru"]), show_alert=True)
            return

        new_language = callback.data.split(":", 1)[1]
        group = await session.get(Group, group_id)
        group.default_language = new_language
        await session.commit()

    await callback.message.edit_text(_LANGUAGE_CHANGED_CONFIRM.get(new_language, _LANGUAGE_CHANGED_CONFIRM["ru"]))
    await callback.answer()
