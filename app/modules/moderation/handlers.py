"""Обработчики капчи для новых участников.

Антиспам и антимат вынесены из этого файла в
app/modules/moderation/middleware.py — см. docstring там: они должны видеть
КАЖДОЕ сообщение раньше, чем до него доберётся любой другой Router (иначе,
например, фото со спам-подписью перехватит media_antifraud раньше, чем
сработает антиспам — aiogram останавливает распространение апдейта на
первом подошедшем обработчике). Капча же завязана на событие chat_member,
а не message — за апдейты с остальными модулями не конкурирует, поэтому
спокойно остаётся обычным Router-обработчиком.
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, ChatMemberUpdated, ChatPermissions
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.db.base import get_session
from app.db.queries import is_module_enabled
from app.modules.moderation import CAPTCHA_KEY
from app.modules.moderation.captcha import generate_math_captcha

router = Router(name="moderation_captcha")

_pending_captchas: dict[tuple[int, int], int] = {}  # (chat_id, user_id) -> правильный ответ

_WELCOME = {
    "ru": "Добро пожаловать, {name}! Решите пример, чтобы получить доступ к чату:\n\n{question}",
    "uz": "Xush kelibsiz, {name}! Chatga kirish uchun misolni yeching:\n\n{question}",
    "en": "Welcome, {name}! Solve this to get access to the chat:\n\n{question}",
}
_NOT_FOR_YOU = {
    "ru": "Эта проверка не для вас.",
    "uz": "Bu tekshiruv siz uchun emas.",
    "en": "This check isn't for you.",
}
_PASSED = {
    "ru": "✅ Проверка пройдена, добро пожаловать в чат!",
    "uz": "✅ Tekshiruvdan o'tdingiz, chatga xush kelibsiz!",
    "en": "✅ Check passed, welcome to the chat!",
}
_WRONG = {
    "ru": "Неверно, попробуйте ещё раз.",
    "uz": "Noto'g'ri, yana urinib ko'ring.",
    "en": "Incorrect, please try again.",
}


@router.chat_member(F.new_chat_member.status == "member")
async def on_new_member_captcha(event: ChatMemberUpdated, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, CAPTCHA_KEY):
            return

    chat_id, user_id = event.chat.id, event.new_chat_member.user.id
    await event.bot.restrict_chat_member(chat_id, user_id, permissions=ChatPermissions(can_send_messages=False))

    captcha = generate_math_captcha()
    _pending_captchas[(chat_id, user_id)] = captcha.correct_answer

    builder = InlineKeyboardBuilder()
    for option in captcha.options:
        builder.button(text=str(option), callback_data=f"captcha:{user_id}:{option}")
    builder.adjust(len(captcha.options))

    welcome = _WELCOME.get(language, _WELCOME["ru"])
    await event.bot.send_message(
        chat_id,
        welcome.format(name=event.new_chat_member.user.full_name, question=captcha.question),
        reply_markup=builder.as_markup(),
    )
    # Автокик при отсутствии ответа за N минут — задача для Celery
    # (docs/ROADMAP.md, Фаза 2 продолжение); здесь реализована только сама
    # проверка ответа, таймаут пока не приведён в действие.


@router.callback_query(F.data.startswith("captcha:"))
async def on_captcha_answer(callback: CallbackQuery, language: str) -> None:
    _, target_user_id_str, answer_str = callback.data.split(":")
    target_user_id, answer = int(target_user_id_str), int(answer_str)

    if callback.from_user.id != target_user_id:
        await callback.answer(_NOT_FOR_YOU.get(language, _NOT_FOR_YOU["ru"]), show_alert=True)
        return

    chat_id = callback.message.chat.id
    correct_answer = _pending_captchas.get((chat_id, target_user_id))
    if correct_answer is None:
        await callback.answer()  # капча уже решена или устарела — молча игнорируем повторное нажатие
        return

    if answer == correct_answer:
        await callback.bot.restrict_chat_member(
            chat_id,
            target_user_id,
            permissions=ChatPermissions(can_send_messages=True),
        )
        _pending_captchas.pop((chat_id, target_user_id), None)
        await callback.message.edit_text(_PASSED.get(language, _PASSED["ru"]))
    else:
        await callback.answer(_WRONG.get(language, _WRONG["ru"]), show_alert=True)
