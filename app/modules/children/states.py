from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class ChildRegistrationStates(StatesGroup):
    entering_name = State()
    awaiting_consent = State()
