"""/note_add, /note_remove, /notes (список) и пассивный триггер: сообщение,
целиком состоящее из "#ключ", возвращает сохранённый текст.

На "не найдено" триггер-поиск (F.text.startswith("#")) молчит — см.
docstring parsing.py::extract_hashtag_trigger. Это осознанно решает и
потенциальное пересечение с системными хэштегами категорий медиа
(app/modules/hashtags/constants.py: #питание, #дз, #оплата, #мероприятие,
#важное) — те используются как подписи к фото, а не отдельными сообщениями,
поэтому extract_hashtag_trigger их не подхватывает вовсе; если владелец
всё же назовёт заметку так же — это его осознанный выбор, а не баг.
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import Note
from app.db.queries import get_member_role, is_module_enabled
from app.modules.notes import MODULE_KEY
from app.modules.notes.formatting import (
    format_invalid_note_args,
    format_module_disabled,
    format_note_not_found,
    format_note_removed,
    format_note_saved,
    format_notes_list,
    format_only_content_managers,
)
from app.modules.notes.parsing import extract_hashtag_trigger, normalize_key, parse_note_add_args

router = Router(name=MODULE_KEY)

# Кто может заводить/удалять официальные ответы группы — то же множество,
# что и EXEMPT_ROLES в quiet_hours (см. его docstring), но объявлено здесь
# заново, а не импортировано оттуда: два разных по смыслу правила, которые
# сейчас совпадают по значению — не повод их связывать одной зависимостью
# между модулями.
_CONTENT_MANAGER_ROLES = ("owner", "admin", "teacher")


@router.message(Command("note_add"))
async def on_note_add(message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        role = await get_member_role(session, group_id, message.from_user.id)
        if role not in _CONTENT_MANAGER_ROLES:
            await message.answer(format_only_content_managers(language))
            return

        if not command.args:
            await message.answer(format_invalid_note_args(language))
            return

        parsed = parse_note_add_args(command.args)
        if parsed is None:
            await message.answer(format_invalid_note_args(language))
            return

        result = await session.execute(select(Note).where(Note.group_id == group_id, Note.key == parsed.key))
        existing = result.scalar_one_or_none()
        if existing is not None:
            existing.text = parsed.text  # /note_add с уже существующим ключом — это обновление, не ошибка
        else:
            session.add(Note(group_id=group_id, key=parsed.key, text=parsed.text, created_by_user_id=db_user_id))
        await session.commit()

    await message.answer(format_note_saved(parsed.key, language))


@router.message(Command("note_remove"))
async def on_note_remove(message: Message, command: CommandObject, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        role = await get_member_role(session, group_id, message.from_user.id)
        if role not in _CONTENT_MANAGER_ROLES:
            await message.answer(format_only_content_managers(language))
            return

        key = normalize_key(command.args or "")
        if not key:
            await message.answer(format_invalid_note_args(language))
            return

        result = await session.execute(select(Note).where(Note.group_id == group_id, Note.key == key))
        note = result.scalar_one_or_none()
        if note is None:
            await message.answer(format_note_not_found(key, language))
            return

        await session.delete(note)
        await session.commit()

    await message.answer(format_note_removed(key, language))


@router.message(Command("notes"))
async def on_notes_list(message: Message, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return

        result = await session.execute(select(Note.key).where(Note.group_id == group_id))
        keys = list(result.scalars())

    await message.answer(format_notes_list(keys, language))


@router.message(F.text.startswith("#"))
async def on_note_lookup(message: Message, group_id: int) -> None:
    key = extract_hashtag_trigger(message.text or "")
    if key is None:
        return

    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            return
        result = await session.execute(select(Note).where(Note.group_id == group_id, Note.key == key))
        note = result.scalar_one_or_none()

    if note is None:
        return  # см. docstring модуля — молчим, не заявляем о каждом непрошедшем "#слово"

    await message.answer(note.text)
