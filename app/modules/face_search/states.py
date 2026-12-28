from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class FaceEnrollmentStates(StatesGroup):
    choosing_child = State()  # только если у родителя больше одного ребёнка в группе
    awaiting_photo = State()
    awaiting_consent = State()
