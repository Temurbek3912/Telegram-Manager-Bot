"""Проверка "готова ли эта группа к сканированию лиц" и глобальный
предохранитель на весь бот. Специфично для face_search, поэтому не в
app/db/queries.py (тот — для запросов, общих для нескольких модулей, см.
его собственный docstring).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Child, FaceProfile


def compliance_confirmed() -> bool:
    """Глобальный замок на весь бот — см. подробный docstring
    app/modules/face_search/__init__.py про то, почему этого недостаточно
    просто задокументировать, нужен именно флаг в .env."""
    return get_settings().face_search_compliance_confirmed


async def group_biometric_consent_complete(session: AsyncSession, group_id: int) -> bool:
    """True только если в группе есть хотя бы один зарегистрированный
    ребёнок И у КАЖДОГО из них есть FaceProfile. Проверяется вживую при
    каждом обращении — не кешируется: если добавили нового ребёнка без
    согласия, сканирование в группе автоматически приостанавливается само
    по себе, без отдельного кода на "не забыть сбросить флаг" (см.
    docstring __init__.py, пункт 2).
    """
    result = await session.execute(select(Child.id).where(Child.group_id == group_id))
    child_ids = set(result.scalars())
    if not child_ids:
        return False  # нет детей — нечего сканировать, это "неприменимо", не "готово"

    result = await session.execute(select(FaceProfile.child_id).where(FaceProfile.child_id.in_(child_ids)))
    consented_ids = set(result.scalars())

    return child_ids.issubset(consented_ids)


async def consent_progress(session: AsyncSession, group_id: int) -> tuple[int, int]:
    """(детей с согласием, всего детей в группе) — для /face_status, чтобы
    показать прогресс, а не только да/нет."""
    result = await session.execute(select(Child.id).where(Child.group_id == group_id))
    child_ids = set(result.scalars())
    if not child_ids:
        return 0, 0

    result = await session.execute(select(FaceProfile.child_id).where(FaceProfile.child_id.in_(child_ids)))
    consented_ids = set(result.scalars())

    return len(consented_ids & child_ids), len(child_ids)
