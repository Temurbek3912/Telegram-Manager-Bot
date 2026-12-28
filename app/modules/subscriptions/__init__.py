"""Подписка организации на премиум-модули (Фаза 3).

Не toggle-модуль в смысле MODULE_REGISTRY: владелец не может "выключить"
себе доступ к собственному биллингу так же, как он выключает antispam —
поэтому здесь нет MODULE_KEY и записи в app/modules/__init__.py. Команды
/subscribe (владелец) и /grant_subscription (суперадмин бота, см.
settings.superadmin_telegram_ids) доступны всегда.

Механика — рекомендация Claude, подтверждённая Темурбеком 26 сентября
2026 (см. docs/ROADMAP.md, раздел "Фаза 3"): платит организация, не
родители; реальная интеграция с Click/Payme/Uzum не подключена — это
внешний блокер (нет merchant-ключей), не блокер кода, см.
app/db/models.py::PaymentProvider.
"""

MODULE_KEY = "subscriptions"  # используется только в i18n-namespace ключей
                                # (subscription.*), НЕ в module_settings —
                                # см. docstring выше
