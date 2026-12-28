"""Celery-приложение для фоновых и периодических задач.

Почему отдельный процесс, а не asyncio.create_task внутри бота: напоминания
о дедлайнах должны продолжать работать, даже если процесс бота
перезапускается (деплой новой версии, краш, обновление зависимостей) — а
задачи внутри самого процесса бота эту ситуацию не переживают, отдельный
воркер с персистентной очередью (Redis) — переживает.

Запуск в проде (MVP-вариант, один процесс на worker+beat, слушающий ВСЕ
очереди включая media_processing — для нагрузки этого продукта на старте
более чем достаточно):

    celery -A app.celery_app worker --beat -l info

Когда видео станет заметно нагружать сервер (см. app/modules/nsfw_filter/
video.py и tasks.py), media_processing стоит вынести на отдельный процесс с
собственной конкурентностью, не трогая остальные задачи:

    celery -A app.celery_app worker -Q media_processing -c 2 -l info
    celery -A app.celery_app worker --beat -Q celery -l info  # всё остальное
"""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

_settings = get_settings()

celery_app = Celery(
    "manager_bot",
    broker=_settings.redis_url,
    backend=_settings.redis_url,
    include=[
        "app.modules.homework.tasks",
        "app.modules.digest.tasks",
        "app.modules.autopost.tasks",
        "app.modules.nsfw_filter.tasks",
        "app.modules.face_search.tasks",
        "app.modules.subscriptions.tasks",
    ],
)

celery_app.conf.update(
    timezone="Asia/Tashkent",
    enable_utc=True,
    task_routes={
        # Отдельная очередь, а не общая ("celery" по умолчанию) — сканирование
        # видео (скачивание файла + декодирование кадров) на порядок тяжелее
        # и медленнее любой другой задачи в проекте; без изоляции всплеск
        # загрузок видео задерживал бы ежеминутную проверку автопостинга и
        # 15-минутные напоминания о ДЗ, стоящие в той же очереди.
        "app.modules.nsfw_filter.tasks.scan_video_for_nsfw": {"queue": "media_processing"},
        # Тот же профиль нагрузки (скачивание + покадровый инференс) — та же
        # очередь, см. app/modules/face_search/tasks.py.
        "app.modules.face_search.tasks.scan_video_for_faces": {"queue": "media_processing"},
    },
    beat_schedule={
        "homework-reminders-every-15-min": {
            "task": "app.modules.homework.tasks.check_homework_reminders",
            "schedule": crontab(minute="*/15"),
        },
        "daily-digest-at-18-00": {
            "task": "app.modules.digest.tasks.send_daily_digests",
            # Время — Asia/Tashkent (см. timezone= выше). Единое время на
            # всю платформу, без настройки per-group — сознательное
            # упрощение MVP, как и в остальных Celery-задачах этого проекта.
            "schedule": crontab(hour=18, minute=0),
        },
        "autopost-check-every-minute": {
            "task": "app.modules.autopost.tasks.send_due_scheduled_posts",
            # Раз в минуту, а не раз в 15 (как у ДЗ) — отложенный пост,
            # в отличие от напоминания о дедлайне, обычно планируют на
            # конкретную минуту ("в 09:00 понедельника"), и опоздание на
            # 0-14 минут здесь заметнее и менее уместно, чем для напоминания.
            "schedule": crontab(minute="*"),
        },
        "disable-lapsed-premium-modules-daily": {
            "task": "app.modules.subscriptions.tasks.disable_lapsed_premium_modules",
            # Раз в сутки достаточно — срок подписки считается днями, не
            # часами, опоздание на несколько часов после полуночи не
            # критично (в отличие от отложенного поста на конкретную
            # минуту выше).
            "schedule": crontab(hour=3, minute=0),
        },
    },
)
