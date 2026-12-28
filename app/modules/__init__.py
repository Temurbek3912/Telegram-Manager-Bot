"""Пакет с функциональными модулями бота.

Реестр модулей (MODULE_REGISTRY) — единственное место, которое нужно
дополнить при добавлении нового модуля, чтобы он появился в /settings.
Сам модуль ничего не знает о других — он просто проверяет свой флаг.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ModuleInfo:
    key: str            # значение module_key в таблице module_settings
    name_i18n_key: str  # ключ локали для отображаемого названия
    phase: int          # для UI: показывать бейдж "скоро", если модуль ещё не реализован
    implemented: bool
    premium: bool = False  # требует активной Subscription (Фаза 3), см.
                            # app/db/queries.py::group_has_active_subscription
                            # и app/modules/subscriptions/


MODULE_REGISTRY: list[ModuleInfo] = [
    ModuleInfo(key="media_antifraud", name_i18n_key="module.media_antifraud.name", phase=1, implemented=True),
    ModuleInfo(key="auto_hashtag", name_i18n_key="module.auto_hashtag.name", phase=1, implemented=True),
    ModuleInfo(key="antispam", name_i18n_key="module.antispam.name", phase=2, implemented=True),
    ModuleInfo(key="antiswear", name_i18n_key="module.antiswear.name", phase=2, implemented=True),
    ModuleInfo(key="captcha", name_i18n_key="module.captcha.name", phase=2, implemented=True),
    ModuleInfo(key="homework", name_i18n_key="module.homework.name", phase=2, implemented=True),
    ModuleInfo(key="attendance", name_i18n_key="module.attendance.name", phase=2, implemented=True),
    ModuleInfo(key="digest", name_i18n_key="module.digest.name", phase=2, implemented=True),
    ModuleInfo(key="autopost", name_i18n_key="module.autopost.name", phase=2, implemented=True),
    ModuleInfo(key="mod_actions", name_i18n_key="module.mod_actions.name", phase=2, implemented=True),
    ModuleInfo(key="nsfw_filter", name_i18n_key="module.nsfw_filter.name", phase=2, implemented=True),
    ModuleInfo(key="quiet_hours", name_i18n_key="module.quiet_hours.name", phase=2, implemented=True),
    ModuleInfo(key="notes", name_i18n_key="module.notes.name", phase=2, implemented=True),
    ModuleInfo(key="face_search", name_i18n_key="module.face_search.name", phase=4, implemented=True, premium=True),
    ModuleInfo(key="group_analytics", name_i18n_key="module.group_analytics.name", phase=2, implemented=True),
]


def get_module(key: str) -> ModuleInfo | None:
    return next((m for m in MODULE_REGISTRY if m.key == key), None)
