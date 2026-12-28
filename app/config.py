"""Конфигурация приложения.

Все настройки читаются из переменных окружения / .env через
pydantic-settings. Ничего не хардкодим — см. docs/ARCHITECTURE.md,
раздел про язык и модульность.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Telegram ---
    bot_token: str = Field(..., alias="BOT_TOKEN")
    superadmin_telegram_ids: str = Field(default="", alias="SUPERADMIN_TELEGRAM_IDS")

    # --- Database ---
    database_url: str = Field(..., alias="DATABASE_URL")
    database_url_sync: str = Field(..., alias="DATABASE_URL_SYNC")

    # --- Redis ---
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # --- Media storage ---
    media_storage_path: str = Field(default="./storage/media", alias="MEDIA_STORAGE_PATH")
    media_storage_backend: str = Field(default="local", alias="MEDIA_STORAGE_BACKEND")
    antifraud_dedup_threshold: int = Field(default=5, alias="ANTIFRAUD_DEDUP_THRESHOLD")
    antifraud_dedup_window_days: int = Field(default=30, alias="ANTIFRAUD_DEDUP_WINDOW_DAYS")

    # --- NSFW-фильтр ---
    # Путь к ONNX-файлу модели. Не задан по умолчанию — фильтр в этом случае
    # просто ничего не проверяет (fail open), а не падает и не блокирует все
    # фото, см. app/modules/nsfw_filter/classifier.py.
    nsfw_model_path: str | None = Field(default=None, alias="NSFW_MODEL_PATH")
    nsfw_score_threshold: float = Field(default=0.8, alias="NSFW_SCORE_THRESHOLD")

    # --- Видео для NSFW-фильтра (app/modules/nsfw_filter/video.py) ---
    # 5 минут по умолчанию — Темурбек прямо просил не гонять покадрово
    # полуторачасовые фильмы; видео длиннее лимита пропускается целиком,
    # без постановки в очередь (см. video.py::should_process_video).
    nsfw_video_max_duration_seconds: int = Field(default=300, alias="NSFW_VIDEO_MAX_DURATION_SECONDS")
    # 20 МБ — классический потолок обычного (не self-hosted) Bot API для
    # скачивания файлов ботом; видео тяжелее следует пропускать раньше, чем
    # пытаться его скачать.
    nsfw_video_max_size_mb: int = Field(default=20, alias="NSFW_VIDEO_MAX_SIZE_MB")
    # Не каждый кадр — раз в N секунд: лицо/сцена не меняются между соседними
    # кадрами, а покадровая обработка дороже в 25-30 раз без выигрыша в
    # точности (см. docstring video.py::sample_frame_indices).
    nsfw_video_sample_interval_seconds: float = Field(default=2.0, alias="NSFW_VIDEO_SAMPLE_INTERVAL_SECONDS")

    # --- Поиск по лицу (Фаза 4, app/modules/face_search) ---
    # ГЛАВНЫЙ замок: пока False, модуль не работает НИ В ОДНОЙ группе, даже
    # если владелец включит его в /settings. Выставляется в True вручную,
    # осознанно, только когда решены оба условия из docs/COMPLIANCE.md —
    # сервер физически в Узбекистане под эти данные и консультация с юристом
    # по локальному закону. См. подробности в
    # app/modules/face_search/__init__.py.
    face_search_compliance_confirmed: bool = Field(default=False, alias="FACE_SEARCH_COMPLIANCE_CONFIRMED")
    # Каталог, куда insightface скачает/будет искать файлы весов моделей.
    # None — пакет использует свой путь по умолчанию (~/.insightface).
    face_search_model_root: str | None = Field(default=None, alias="FACE_SEARCH_MODEL_ROOT")
    face_search_match_threshold: float = Field(default=0.45, alias="FACE_SEARCH_MATCH_THRESHOLD")

    # --- Localization ---
    default_language: str = Field(default="ru", alias="DEFAULT_LANGUAGE")
    supported_languages: str = Field(default="ru,uz,en", alias="SUPPORTED_LANGUAGES")

    # --- Environment ---
    environment: str = Field(default="development", alias="ENVIRONMENT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def superadmin_ids(self) -> list[int]:
        return [int(x) for x in self.superadmin_telegram_ids.split(",") if x.strip()]

    @property
    def languages(self) -> list[str]:
        return [x.strip() for x in self.supported_languages.split(",") if x.strip()]


@lru_cache
def get_settings() -> Settings:
    """Синглтон настроек. Кешируется на процесс — .env читается один раз.

    Используйте `from app.config import get_settings` и вызывайте функцию,
    а не импортируйте объект напрямую — так настройки легко подменить в
    тестах через `get_settings.cache_clear()`.
    """
    return Settings()  # type: ignore[call-arg]
