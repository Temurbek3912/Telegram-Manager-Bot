"""/enroll_face (пошаговый мастер с явным согласием), /find_child,
/delete_child_data, /face_status.

Адресация ребёнка — точное совпадение по имени среди СВОИХ детей
(Child.parent_user_id == requester), тот же приём, что и в
app/modules/children/handlers.py::on_remove_child. Не переизобретаем
способ адресации заново.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import delete, select

from app.db.base import get_session
from app.db.models import Child, FaceProfile, FaceSearchAuditLog, MediaFaceMatch
from app.db.queries import is_module_enabled
from app.modules.face_search import MODULE_KEY
from app.modules.face_search.consent import compliance_confirmed, consent_progress
from app.modules.face_search.engine import get_face_embeddings
from app.modules.face_search.formatting import (
    format_ask_for_photo,
    format_child_no_profile,
    format_child_not_found,
    format_choose_child,
    format_choose_range,
    format_consent_text,
    format_data_deleted,
    format_delete_usage,
    format_engine_unavailable,
    format_enrollment_cancelled,
    format_enrollment_success,
    format_face_status,
    format_feature_globally_disabled,
    format_find_usage,
    format_module_disabled,
    format_multiple_faces_detected,
    format_no_children_registered,
    format_no_face_detected,
    format_no_matches_in_range,
    format_no_profile_to_delete,
    format_range_button_label,
    format_scanning_not_active,
    format_search_results_header,
)
from app.modules.face_search.ranges import RANGE_CODES, is_valid_range_code, range_cutoff
from app.modules.face_search.states import FaceEnrollmentStates

router = Router(name=MODULE_KEY)

_AGREE_LABEL = {"ru": "✅ Согласен(на)", "uz": "✅ Roziman", "en": "✅ I agree"}
_DECLINE_LABEL = {"ru": "❌ Отмена", "uz": "❌ Bekor qilish", "en": "❌ Cancel"}


@router.message(Command("enroll_face"))
async def on_enroll_face_start(
    message: Message, state: FSMContext, group_id: int, db_user_id: int, language: str
) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return
        if not compliance_confirmed():
            await message.answer(format_feature_globally_disabled(language))
            return

        result = await session.execute(
            select(Child).where(Child.group_id == group_id, Child.parent_user_id == db_user_id)
        )
        children = list(result.scalars())

    if not children:
        await message.answer(format_no_children_registered(language))
        return

    if len(children) == 1:
        child = children[0]
        await state.update_data(child_id=child.id, child_name=child.full_name)
        await message.answer(format_ask_for_photo(child.full_name, language))
        await state.set_state(FaceEnrollmentStates.awaiting_photo)
        return

    builder = InlineKeyboardBuilder()
    for child in children:
        builder.button(text=child.full_name, callback_data=f"face_enroll_child:{child.id}")
    builder.adjust(1)
    await message.answer(
        format_choose_child([c.full_name for c in children], language), reply_markup=builder.as_markup()
    )
    await state.set_state(FaceEnrollmentStates.choosing_child)


@router.callback_query(FaceEnrollmentStates.choosing_child, F.data.startswith("face_enroll_child:"))
async def on_child_chosen(
    callback: CallbackQuery, state: FSMContext, group_id: int, db_user_id: int, language: str
) -> None:
    child_id = int(callback.data.split(":", 1)[1])
    async with get_session() as session:
        child = await session.get(Child, child_id)
        if child is None or child.group_id != group_id or child.parent_user_id != db_user_id:
            await callback.answer()
            return
        child_name = child.full_name

    await state.update_data(child_id=child_id, child_name=child_name)
    await callback.message.edit_text(format_ask_for_photo(child_name, language))
    await state.set_state(FaceEnrollmentStates.awaiting_photo)
    await callback.answer()


@router.message(FaceEnrollmentStates.awaiting_photo, F.photo)
async def on_reference_photo_received(message: Message, state: FSMContext, language: str) -> None:
    data = await state.get_data()
    child_name = data.get("child_name", "")
    file_id = message.photo[-1].file_id
    await state.update_data(file_id=file_id)

    builder = InlineKeyboardBuilder()
    builder.button(text=_AGREE_LABEL.get(language, _AGREE_LABEL["ru"]), callback_data="face_consent:agree")
    builder.button(text=_DECLINE_LABEL.get(language, _DECLINE_LABEL["ru"]), callback_data="face_consent:decline")
    builder.adjust(1)
    await message.answer(format_consent_text(child_name, language), reply_markup=builder.as_markup())
    await state.set_state(FaceEnrollmentStates.awaiting_consent)


@router.callback_query(FaceEnrollmentStates.awaiting_consent, F.data == "face_consent:decline")
async def on_consent_declined(callback: CallbackQuery, state: FSMContext, language: str) -> None:
    await state.clear()
    await callback.message.edit_text(format_enrollment_cancelled(language))
    await callback.answer()


@router.callback_query(FaceEnrollmentStates.awaiting_consent, F.data == "face_consent:agree")
async def on_consent_agreed(
    callback: CallbackQuery, state: FSMContext, bot: Bot, db_user_id: int, language: str
) -> None:
    data = await state.get_data()
    child_id = data.get("child_id")
    child_name = data.get("child_name", "")
    file_id = data.get("file_id")

    if not child_id or not file_id:
        await state.clear()
        await callback.message.edit_text(format_enrollment_cancelled(language))
        await callback.answer()
        return

    file_info = await bot.get_file(file_id)
    file_bytes_io = await bot.download_file(file_info.file_path)
    image_bytes = file_bytes_io.read()

    embeddings = get_face_embeddings(image_bytes)

    if embeddings is None:
        await callback.message.edit_text(format_engine_unavailable(language))
        await state.clear()
        await callback.answer()
        return

    if len(embeddings) == 0:
        await callback.message.edit_text(format_no_face_detected(language))
        await state.set_state(FaceEnrollmentStates.awaiting_photo)  # даём попробовать другое фото
        await callback.answer()
        return

    if len(embeddings) > 1:
        await callback.message.edit_text(format_multiple_faces_detected(len(embeddings), language))
        await state.set_state(FaceEnrollmentStates.awaiting_photo)
        await callback.answer()
        return

    embedding = embeddings[0]
    now = datetime.now(timezone.utc)

    async with get_session() as session:
        result = await session.execute(select(FaceProfile).where(FaceProfile.child_id == child_id))
        profile = result.scalar_one_or_none()
        if profile is None:
            session.add(
                FaceProfile(
                    child_id=child_id,
                    embedding_json=json.dumps(embedding),
                    embedding_dim=len(embedding),
                    consent_given_at=now,
                    consented_by_user_id=db_user_id,
                )
            )
        else:
            # Повторная регистрация (например, первое фото было плохого
            # качества) — согласие переподтверждается заново, а не молча
            # остаётся от первого раза.
            profile.embedding_json = json.dumps(embedding)
            profile.embedding_dim = len(embedding)
            profile.consent_given_at = now
            profile.consented_by_user_id = db_user_id
        await session.commit()

    await callback.message.edit_text(format_enrollment_success(child_name, language))
    await state.clear()
    await callback.answer()


@router.message(Command("face_status"))
async def on_face_status(message: Message, group_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return
        consented, total = await consent_progress(session, group_id)

    await message.answer(format_face_status(consented, total, language))


@router.message(Command("find_child"))
async def on_find_child(
    message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str
) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(format_module_disabled(language))
            return
        if not compliance_confirmed():
            await message.answer(format_feature_globally_disabled(language))
            return

        if not command.args:
            await message.answer(format_find_usage(language))
            return

        name = command.args.strip()
        result = await session.execute(
            select(Child).where(
                Child.group_id == group_id, Child.parent_user_id == db_user_id, Child.full_name == name
            )
        )
        child = result.scalar_one_or_none()
        if child is None:
            await message.answer(format_child_not_found(name, language))
            return

        consented, total = await consent_progress(session, group_id)
        if total == 0 or consented != total:
            await message.answer(format_scanning_not_active(consented, total, language))
            return

        profile_result = await session.execute(select(FaceProfile).where(FaceProfile.child_id == child.id))
        if profile_result.scalar_one_or_none() is None:
            await message.answer(format_child_no_profile(child.full_name, language))
            return

        child_id, child_name = child.id, child.full_name

    # Сам поиск (и запись в FaceSearchAuditLog) происходит только после
    # выбора периода в on_range_chosen — раньше искали сразу по всей базе
    # совпадений для ребёнка, без ограничения по дате.
    builder = InlineKeyboardBuilder()
    for code in RANGE_CODES:
        builder.button(
            text=format_range_button_label(code, language), callback_data=f"face_find_range:{child_id}:{code}"
        )
    builder.adjust(2)
    await message.answer(format_choose_range(child_name, language), reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("face_find_range:"))
async def on_range_chosen(callback: CallbackQuery, bot: Bot, group_id: int, db_user_id: int, language: str) -> None:
    _, child_id_str, range_code = callback.data.split(":")
    child_id = int(child_id_str)

    if not is_valid_range_code(range_code):
        await callback.answer()
        return

    async with get_session() as session:
        # Повторная проверка владения ребёнком прямо в колбэке — тот же
        # приём, что и в on_child_chosen: между показом клавиатуры и
        # нажатием кнопки состояние могло не измениться, но полагаться на
        # то, что раз кнопка была показана, значит она безопасна, — не
        # тот принцип, на котором строится весь остальной проект.
        child = await session.get(Child, child_id)
        if child is None or child.group_id != group_id or child.parent_user_id != db_user_id:
            await callback.answer()
            return
        child_name = child.full_name

        cutoff = range_cutoff(range_code, datetime.now(timezone.utc))
        query = select(MediaFaceMatch).where(MediaFaceMatch.group_id == group_id, MediaFaceMatch.child_id == child_id)
        if cutoff is not None:
            query = query.where(MediaFaceMatch.matched_at >= cutoff)
        matches_result = await session.execute(query)
        matches = list(matches_result.scalars())

        session.add(
            FaceSearchAuditLog(
                group_id=group_id, requested_by_user_id=db_user_id, child_id=child_id, results_count=len(matches)
            )
        )
        await session.commit()

    if not matches:
        await callback.message.edit_text(format_no_matches_in_range(child_name, range_code, language))
        await callback.answer()
        return

    await callback.message.edit_text(format_search_results_header(child_name, len(matches), range_code, language))
    await callback.answer()
    for match in matches:
        if match.media_type == "video":
            await bot.send_video(callback.message.chat.id, match.file_id)
        else:
            await bot.send_photo(callback.message.chat.id, match.file_id)


@router.message(Command("delete_child_data"))
async def on_delete_child_data(
    message: Message, command: CommandObject, group_id: int, db_user_id: int, language: str
) -> None:
    """Право на отзыв согласия — работает НЕЗАВИСИМО от того, включён ли
    сейчас модуль тумблером: владелец мог выключить face_search, а данные
    в БД остаться. Право на удаление не должно зависеть от чужого тумблера
    (см. docs/COMPLIANCE.md, пункт 4)."""
    if not command.args:
        await message.answer(format_delete_usage(language))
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
            await message.answer(format_child_not_found(name, language))
            return

        profile_result = await session.execute(select(FaceProfile).where(FaceProfile.child_id == child.id))
        profile = profile_result.scalar_one_or_none()
        if profile is None:
            await message.answer(format_no_profile_to_delete(child.full_name, language))
            return

        await session.delete(profile)
        await session.execute(
            delete(MediaFaceMatch).where(MediaFaceMatch.child_id == child.id, MediaFaceMatch.group_id == group_id)
        )
        await session.commit()
        child_name = child.full_name

    await message.answer(format_data_deleted(child_name, language))
