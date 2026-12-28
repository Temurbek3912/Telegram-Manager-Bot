"""Обработчики переклички.

Один день = одна AttendanceSession на группу. В список попадают только дети
с подтверждённым согласием родителя (Child.consent_given_at is not None) —
прямое следствие текста согласия в /add_child: "имя ребёнка будет видно в
перекличках".
"""
from __future__ import annotations

from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select

from app.db.base import get_session
from app.db.models import AttendanceRecord, AttendanceSession, Child
from app.db.models import AttendanceStatus as DBAttendanceStatus
from app.db.queries import is_module_enabled
from app.modules.attendance import MODULE_KEY
from app.modules.attendance.state import (
    AttendanceStatus,
    build_summary,
    format_summary_text,
    next_status,
    status_icon,
)
from app.utils.timezone import TASHKENT_TZ

router = Router(name=MODULE_KEY)


async def _consented_children(session, group_id: int) -> list[Child]:
    result = await session.execute(
        select(Child).where(Child.group_id == group_id, Child.consent_given_at.is_not(None))
    )
    return list(result.scalars())


async def _build_keyboard(
    session, attendance_session_id: int, children: list[Child], language: str
) -> InlineKeyboardBuilder:
    result = await session.execute(
        select(AttendanceRecord).where(AttendanceRecord.session_id == attendance_session_id)
    )
    existing = {r.child_id: AttendanceStatus(r.status.value) for r in result.scalars()}

    builder = InlineKeyboardBuilder()
    for child in children:
        status = existing.get(child.id, AttendanceStatus.UNMARKED)
        builder.button(
            text=f"{status_icon(status)} {child.full_name}",
            callback_data=f"attendance_toggle:{attendance_session_id}:{child.id}",
        )
    finish_labels = {"ru": "✅ Завершить", "uz": "✅ Yakunlash", "en": "✅ Finish"}
    builder.button(
        text=finish_labels.get(language, finish_labels["ru"]),
        callback_data=f"attendance_done:{attendance_session_id}",
    )
    builder.adjust(1)
    return builder


_MODULE_DISABLED = {
    "ru": "Модуль переклички выключен. Владелец может включить его в /settings.",
    "uz": "Yo'qlama moduli o'chirilgan. Egasi uni /settings orqali yoqishi mumkin.",
    "en": "The attendance module is off. The owner can turn it on in /settings.",
}
_NO_CHILDREN = {
    "ru": "В группе пока нет ни одного зарегистрированного ребёнка. Попросите родителей использовать /add_child.",
    "uz": "Guruhda hali birorta ham ro'yxatdan o'tgan bola yo'q. Ota-onalardan /add_child dan foydalanishni so'rang.",
    "en": "There are no registered children in the group yet. Ask parents to use /add_child.",
}


@router.message(Command("attendance"))
async def on_start_attendance(message: Message, group_id: int, db_user_id: int, language: str) -> None:
    async with get_session() as session:
        if not await is_module_enabled(session, group_id, MODULE_KEY):
            await message.answer(_MODULE_DISABLED.get(language, _MODULE_DISABLED["ru"]))
            return

        today = datetime.now(TASHKENT_TZ).date()
        result = await session.execute(
            select(AttendanceSession).where(
                AttendanceSession.group_id == group_id, AttendanceSession.session_date == today
            )
        )
        attendance_session = result.scalar_one_or_none()
        if attendance_session is None:
            attendance_session = AttendanceSession(
                group_id=group_id, session_date=today, created_by_user_id=db_user_id
            )
            session.add(attendance_session)
            await session.flush()
            await session.commit()

        children = await _consented_children(session, group_id)
        if not children:
            await message.answer(_NO_CHILDREN.get(language, _NO_CHILDREN["ru"]))
            return

        builder = await _build_keyboard(session, attendance_session.id, children, language)

    prompts = {
        "ru": f"📋 Перекличка на {today.strftime('%d.%m.%Y')}. Нажимайте на имя, чтобы отметить присутствие:",
        "uz": f"📋 {today.strftime('%d.%m.%Y')} uchun yo'qlama. Ismni bosib, holatini belgilang:",
        "en": f"📋 Attendance for {today.strftime('%d.%m.%Y')}. Tap a name to mark it:",
    }
    await message.answer(
        prompts.get(language, prompts["ru"]),
        reply_markup=builder.as_markup(),
    )


@router.callback_query(F.data.startswith("attendance_toggle:"))
async def on_toggle_attendance(callback: CallbackQuery, group_id: int, db_user_id: int, language: str) -> None:
    """`group_id` обязателен здесь, хотя раньше без него обходились: без
    проверки `attendance_session.group_id == group_id` перед любым
    действием callback_data вида "attendance_toggle:ЧУЖОЙ_ID:ЧУЖОЙ_ID"
    позволил бы отметить/увидеть перекличку другой группы — тот же класс
    риска, что и утечка между группами в face_search/media_antifraud, там
    он изначально закрыт скоупингом по group_id в каждом запросе, здесь
    его не было. См. HANDOFF.md, пункт 32."""
    _, session_id_str, child_id_str = callback.data.split(":")
    attendance_session_id, child_id = int(session_id_str), int(child_id_str)

    async with get_session() as session:
        attendance_session = await session.get(AttendanceSession, attendance_session_id)
        if attendance_session is None or attendance_session.group_id != group_id:
            await callback.answer()
            return

        result = await session.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.session_id == attendance_session_id, AttendanceRecord.child_id == child_id
            )
        )
        record = result.scalar_one_or_none()
        current = AttendanceStatus(record.status.value) if record else AttendanceStatus.UNMARKED
        new_status = next_status(current)

        if record is None:
            session.add(
                AttendanceRecord(
                    session_id=attendance_session_id,
                    child_id=child_id,
                    status=DBAttendanceStatus(new_status.value),
                    marked_by_user_id=db_user_id,
                )
            )
        else:
            record.status = DBAttendanceStatus(new_status.value)
            record.marked_by_user_id = db_user_id
        await session.commit()

        children = await _consented_children(session, group_id)
        builder = await _build_keyboard(session, attendance_session_id, children, language)

    await callback.message.edit_reply_markup(reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("attendance_done:"))
async def on_finish_attendance(callback: CallbackQuery, group_id: int, language: str) -> None:
    attendance_session_id = int(callback.data.split(":", 1)[1])

    async with get_session() as session:
        attendance_session = await session.get(AttendanceSession, attendance_session_id)
        if attendance_session is None or attendance_session.group_id != group_id:
            await callback.answer()
            return

        children = await _consented_children(session, group_id)

        records_result = await session.execute(
            select(AttendanceRecord).where(AttendanceRecord.session_id == attendance_session_id)
        )
        status_by_child = {r.child_id: AttendanceStatus(r.status.value) for r in records_result.scalars()}

    records = [(child.full_name, status_by_child.get(child.id, AttendanceStatus.UNMARKED)) for child in children]
    summary = build_summary(records)
    await callback.message.edit_text(format_summary_text(summary, language))
    await callback.answer()
