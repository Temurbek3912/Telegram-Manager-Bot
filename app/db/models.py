"""Схема данных всей платформы.

Дизайн-принцип (см. docs/ARCHITECTURE.md): переделывать миграции — дорого,
дописывать модули — дёшево. Поэтому здесь заложены модели под все фазы,
даже если код, который их использует, появится позже.

Таблицы под векторы лиц (face embeddings: FaceProfile, MediaFaceMatch,
FaceSearchAuditLog, см. ниже) реализованы в Фазе 4. Физически они лежат в
ТОЙ ЖЕ базе, что и остальные таблицы — это НЕ отменяет требование о
физически отдельной инфраструктуре внутри Узбекистана для биометрии: какая
база реально используется при разворачивании — решение Темурбека, не то,
что можно закрепить в самой схеме (см. docs/COMPLIANCE.md).
"""
from __future__ import annotations

import enum
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


# --------------------------------------------------------------------------
# Enums
# --------------------------------------------------------------------------

class OrganizationType(str, enum.Enum):
    KINDERGARTEN = "kindergarten"
    SCHOOL = "school"
    UNIVERSITY = "university"
    COMPANY = "company"
    OTHER = "other"


class UserRole(str, enum.Enum):
    OWNER = "owner"          # владелец бота в группе — единственный, кто включает модули
    ADMIN = "admin"          # завуч/зам, может модерировать, но не менять тумблеры
    TEACHER = "teacher"      # воспитатель/преподаватель/куратор — публикует контент
    PARENT = "parent"        # родитель/студент как получатель
    STUDENT = "student"


class MediaCategory(str, enum.Enum):
    FOOD = "food"            # фото еды — основной кейс антифрода
    EVENT = "event"
    HOMEWORK = "homework"
    VIDEO_REPORT = "video_report"
    OTHER = "other"


class ModerationAction(str, enum.Enum):
    WARN = "warn"
    MUTE = "mute"
    KICK = "kick"
    BAN = "ban"


class CollectionStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"


class AttendanceStatus(str, enum.Enum):
    PRESENT = "present"
    ABSENT = "absent"
    # Нет значения UNMARKED: "не отмечен" — это просто отсутствие строки
    # AttendanceRecord для ребёнка в данной сессии, см. AttendanceRecord ниже
    # и app/modules/attendance/state.py (там есть свой UNMARKED — для UI).


class ScheduledPostStatus(str, enum.Enum):
    PENDING = "pending"      # ждёт своего времени
    SENT = "sent"            # Celery-задача успешно отправила
    CANCELLED = "cancelled"  # отменено автором/владельцем, либо модуль
                              # был выключен к моменту отправки (см.
                              # app/modules/autopost/tasks.py)
    FAILED = "failed"        # Telegram вернул ошибку при отправке (группа
                              # удалила бота, чат заблокирован и т.п.)


# --------------------------------------------------------------------------
# Организации и группы
# --------------------------------------------------------------------------

class Organization(Base):
    """Сад / школа / вуз / компания. Верхний уровень мультитенантности."""

    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    org_type: Mapped[OrganizationType] = mapped_column(SAEnum(OrganizationType))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    groups: Mapped[list["Group"]] = relationship(back_populates="organization")


class Group(Base):
    """Конкретный Telegram-чат/канал, привязанный к организации."""

    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_chat_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    default_language: Mapped[str] = mapped_column(String(8), default="ru")
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    # NULL означает "не настроено владельцем" — модуль quiet_hours в этом
    # случае использует свои DEFAULT_QUIET_START/END (см.
    # app/modules/quiet_hours/logic.py), а не считает тихие часы выключенными:
    # включённость самой фичи регулируется отдельно, через ModuleSettings,
    # как и везде в проекте.
    quiet_hours_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    quiet_hours_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    organization: Mapped["Organization | None"] = relationship(back_populates="groups")
    module_settings: Mapped[list["ModuleSettings"]] = relationship(back_populates="group")
    memberships: Mapped[list["GroupMembership"]] = relationship(back_populates="group")


class User(Base):
    """Telegram-пользователь. Роль хранится не здесь, а в GroupMembership —
    один и тот же человек может быть учителем в одной группе и родителем в
    другой (например, преподаватель, чей ребёнок учится в этом же саду).
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    language: Mapped[str | None] = mapped_column(String(8), nullable=True)  # override группы
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    memberships: Mapped[list["GroupMembership"]] = relationship(back_populates="user")


class GroupMembership(Base):
    """Роль конкретного пользователя в конкретной группе."""

    __tablename__ = "group_memberships"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    group: Mapped["Group"] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(back_populates="memberships")


class Child(Base):
    """Ребёнок/учащийся, привязанный к родителю.

    consent_given_at — момент, когда родитель подтвердил, что понимает и
    согласен: (1) имя ребёнка будет использоваться внутри группы (перекличка,
    списки), (2) публикуемые в группе фото/отчёты могут включать его ребёнка.
    Это НЕ согласие на биометрию/распознавание лиц — для того потребуется
    отдельное, более строгое согласие в Фазе 4 (см. docs/COMPLIANCE.md),
    когда появится сама технология. Здесь — базовое информированное согласие,
    без которого лучше вообще не заводить запись о ребёнке, раз уж родитель
    и так должен явно подтвердить это на старте, а не постфактум при запуске
    более чувствительных функций.
    """

    __tablename__ = "children"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    parent_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    consent_given_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------------------------------
# Модульные тумблеры (ядро "владелец включает вручную")
# --------------------------------------------------------------------------

class ModuleSettings(Base):
    """Один флаг = один модуль включён/выключен для конкретной группы.

    module_key — строковый идентификатор модуля, например:
    "media_antifraud", "auto_hashtag", "antispam", "captcha", "digest".
    Список валидных ключей живёт в коде модулей (см. app/modules/*/__init__.py
    атрибут MODULE_KEY), а не хардкодится здесь, чтобы добавление модуля не
    требовало миграции.
    """

    __tablename__ = "module_settings"
    __table_args__ = (UniqueConstraint("group_id", "module_key", name="uq_group_module"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    module_key: Mapped[str] = mapped_column(String(64))
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    group: Mapped["Group"] = relationship(back_populates="module_settings")


# --------------------------------------------------------------------------
# Антифрод-медиа (Фаза 1 — уже используется)
# --------------------------------------------------------------------------

class MediaFile(Base):
    """Загруженное фото/видео, прошедшее (или нет) антифрод-проверку.

    phash — перцептивный хеш (см. app/modules/media_antifraud/dedup.py),
    основной сигнал антифрода. exif_* — вспомогательный сигнал, может быть
    пустым (Telegram часто стирает EXIF, см. docs/ARCHITECTURE.md).
    """

    __tablename__ = "media_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    uploader_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[MediaCategory] = mapped_column(SAEnum(MediaCategory))

    telegram_file_id: Mapped[str] = mapped_column(String(255))
    telegram_file_unique_id: Mapped[str] = mapped_column(String(255), index=True)

    phash: Mapped[str] = mapped_column(String(64), index=True)
    exif_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exif_gps_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    exif_gps_lon: Mapped[float | None] = mapped_column(Float, nullable=True)

    is_duplicate_of: Mapped[int | None] = mapped_column(ForeignKey("media_files.id"), nullable=True)
    duplicate_distance: Mapped[int | None] = mapped_column(Integer, nullable=True)  # расстояние Хэмминга

    watermarked: Mapped[bool] = mapped_column(Boolean, default=False)
    storage_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------------------------------
# Модерация (Фаза 2 — модель есть, фильтры будут позже)
# --------------------------------------------------------------------------

class ModerationEvent(Base):
    """Лог действий модерации. В Фазе 1 сюда ничего не пишется автоматически —
    таблица существует, чтобы UI тумблеров (`/settings`) мог отобразить
    заготовленные переключатели antispam/antimat/captcha без миграции позже.
    """

    __tablename__ = "moderation_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    target_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)  # null = бот
    action: Mapped[ModerationAction] = mapped_column(SAEnum(ModerationAction))
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------------------------------
# Домашние задания (Фаза 2, продолжение)
# --------------------------------------------------------------------------

class Homework(Base):
    """Домашнее задание с дедлайном и авто-напоминаниями (24ч/3ч/1ч).

    reminder_*_sent — простые флаги вместо отдельной таблицы напоминаний:
    ровно три предопределённых окна (см. app/modules/homework/reminders.py),
    отдельная таблица добавила бы JOIN ради того, что и так умещается в три
    колонки. Если в будущем окна станут настраиваемыми per-group — тогда
    имеет смысл вынести в отдельную таблицу, не раньше.
    """

    __tablename__ = "homework"
    __table_args__ = (Index("ix_homework_group_deadline", "group_id", "deadline"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    reminder_24h_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    reminder_3h_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    reminder_1h_sent: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------------------------------
# Отложенный автопостинг (Фаза 2, продолжение)
# --------------------------------------------------------------------------

class ScheduledPost(Base):
    """Текстовый пост, который нужно опубликовать в группе в заданное время.

    Только текст (без вложений) в первой версии — см. docstring в
    app/modules/autopost/parsing.py, почему медиа сознательно не включены
    сразу. Без recurrence (повтора по расписанию): не было явного запроса на
    периодические автопосты (в отличие от дайджеста, который по своей природе
    ежедневный) — добавить поле потом дешевле, чем поддерживать неиспользуемую
    ветку логики сейчас (тот же принцип, что и в Homework.reminder_*_sent).
    """

    __tablename__ = "scheduled_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[ScheduledPostStatus] = mapped_column(
        SAEnum(ScheduledPostStatus), default=ScheduledPostStatus.PENDING
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------------------------------
# Посещаемость / перекличка (Фаза 2, продолжение)
# --------------------------------------------------------------------------

class AttendanceSession(Base):
    """Одна перекличка = один календарный день для одной группы."""

    __tablename__ = "attendance_sessions"
    __table_args__ = (UniqueConstraint("group_id", "session_date", name="uq_group_session_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    session_date: Mapped[date] = mapped_column(Date)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AttendanceRecord(Base):
    """Отметка одного ребёнка в рамках одной сессии переклички.

    Отсутствие строки для ребёнка в данной сессии = "не отмечен" — поэтому
    здесь нет статуса UNMARKED, только PRESENT/ABSENT (см. также
    app/modules/attendance/state.py, где UNMARKED существует отдельно, но
    только как значение по умолчанию для UI, не для хранения).
    """

    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint("session_id", "child_id", name="uq_session_child"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("attendance_sessions.id"))
    child_id: Mapped[int] = mapped_column(ForeignKey("children.id"))
    status: Mapped[AttendanceStatus] = mapped_column(SAEnum(AttendanceStatus))
    marked_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    marked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# --------------------------------------------------------------------------
# Финансы (Фаза 3)
# --------------------------------------------------------------------------

class Collection(Base):
    """Сбор денег (на подарок, экскурсию, ремонт и т.д.).

    ПРЕВЗОЙДЕНО решением от 26 сентября 2026: Темурбек отклонил саму идею
    сборов с родителей ("сборы это как-то не очень", см. docs/ROADMAP.md,
    раздел "Фаза 3") ещё 10 сентября, а 26 сентября подтвердил замену —
    платную подписку организации (Subscription, см. ниже), а не сбор с
    родителей. Эта таблица и Contribution ниже оставлены как есть (не
    удалены и не отредактированы) по принципу "переделывать миграции —
    дорого" (docs/ARCHITECTURE.md) — они просто не используются НИКАКИМ
    хендлером и не должны использоваться: если видишь здесь код, который
    начинает их использовать, это почти наверняка ошибка, а не переоткрытие
    старой идеи. Модель монетизации — Subscription.
    """

    __tablename__ = "collections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    title: Mapped[str] = mapped_column(String(255))
    target_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="UZS")
    status: Mapped[CollectionStatus] = mapped_column(SAEnum(CollectionStatus), default=CollectionStatus.OPEN)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contributions: Mapped[list["Contribution"]] = relationship(back_populates="collection")


class Contribution(Base):
    """Взнос конкретного родителя в сбор — см. docstring Collection выше:
    ПРЕВЗОЙДЕНО, не используется ни одним хендлером."""

    __tablename__ = "contributions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    collection_id: Mapped[int] = mapped_column(ForeignKey("collections.id"))
    payer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[float] = mapped_column(Float)
    receipt_telegram_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confirmed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    payment_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)  # click|payme|uzum|manual
    provider_txn_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    collection: Mapped["Collection"] = relationship(back_populates="contributions")


class SubscriptionStatus(str, enum.Enum):
    ACTIVE = "active"
    # Нет отдельного EXPIRED: "истекла" — это ACTIVE с expires_at в прошлом,
    # проверяется вживую (см. app/db/queries.py::group_has_active_
    # subscription), а не хранится отдельным полем — тот же приём, что и
    # у group_biometric_consent_complete в face_search/consent.py: одно
    # поле статуса не может рассинхронизироваться со временем сервера,
    # потому что не дублирует то, что и так считается по expires_at.
    CANCELLED = "cancelled"


class PaymentProvider(str, enum.Enum):
    MANUAL = "manual"  # единственный реально работающий способ сейчас —
                        # активирует суперадмин командой, см.
                        # app/modules/subscriptions/handlers.py
    CLICK = "click"
    PAYME = "payme"
    UZUM = "uzum"


class Subscription(Base):
    """Платная подписка ОРГАНИЗАЦИИ на премиум-модули (Фаза 3, решение от
    26 сентября 2026 — см. docstring Collection выше). Одна запись на
    группу (не история): продление — обновление той же строки, а не новая
    запись, см. docstring group_id ниже.

    Премиум-модули помечены полем `premium=True` в MODULE_REGISTRY
    (app/modules/__init__.py) — сейчас это только face_search. Реальная
    интеграция с Click/Payme/Uzum не подключена: platform_provider/
    external_reference заполняются вручную суперадмином до появления
    настоящих merchant-ключей (внешний блокер, не блокер кода — см.
    docs/ROADMAP.md, раздел "Фаза 3").
    """

    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # unique=True: одна запись на группу, продление обновляет expires_at
    # этой же строки, а не создаёт новую — история платежей вне MVP-скоупа,
    # если понадобится позже, это отдельная таблица, а не изменение этой.
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), unique=True)
    status: Mapped[SubscriptionStatus] = mapped_column(SAEnum(SubscriptionStatus), default=SubscriptionStatus.ACTIVE)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payment_provider: Mapped[PaymentProvider] = mapped_column(
        SAEnum(PaymentProvider), default=PaymentProvider.MANUAL
    )
    external_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    activated_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# --------------------------------------------------------------------------
# Заметки/FAQ (Фаза 2, продолжение)
# --------------------------------------------------------------------------

class Note(Base):
    """Сохранённый ответ на часто задаваемый вопрос: `#правила`, `#меню`,
    `#расписание`. key хранится в нормализованном виде (нижний регистр, без
    "#") — само "#" добавляется только при отображении/сравнении с
    сообщением пользователя, см. app/modules/notes/parsing.py.
    """

    __tablename__ = "notes"
    __table_args__ = (UniqueConstraint("group_id", "key", name="uq_group_note_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    key: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# --------------------------------------------------------------------------
# Поиск по лицу (Фаза 4 — см. docs/COMPLIANCE.md, ОБЯЗАТЕЛЬНО перед использованием)
# --------------------------------------------------------------------------

class FaceProfile(Base):
    """Эталонный эмбеддинг лица конкретного ребёнка — НЕ фото, а вектор чисел
    (см. docstring app/modules/face_search/engine.py про разницу между
    эмбеддингом и хешем). Само фото после вычисления эмбеддинга не хранится:
    вектор нельзя тривиально развернуть обратно в изображение, это заметно
    снижает риск при утечке по сравнению с хранением исходных фото лиц (см.
    docs/COMPLIANCE.md, пункт 2).

    consent_given_at здесь NOT NULL (в отличие от Child.consent_given_at,
    который nullable) — согласие на биометрию обязано существовать в момент
    создания записи, это не то, что можно "донастроить потом": сама причина
    существования строки — то, что согласие уже дано.
    """

    __tablename__ = "face_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("children.id"), unique=True)
    embedding_json: Mapped[str] = mapped_column(Text)  # JSON-массив float; см. ARCHITECTURE.md про отказ от pgvector в MVP
    embedding_dim: Mapped[int] = mapped_column(Integer)
    consent_given_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consented_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MediaFaceMatch(Base):
    """Найденное совпадение: этот ребёнок есть на этом медиафайле.

    file_id — телеграмовский идентификатор файла, а не сам файл: чтобы
    отдать результат поиска, боту достаточно переслать по file_id, сам файл
    остаётся на серверах Telegram и не дублируется на нашей стороне (см.
    обсуждение с Темурбеком — "скачивает на память телефона, а не на
    сервер").
    """

    __tablename__ = "media_face_matches"
    __table_args__ = (
        UniqueConstraint("group_id", "message_id", "child_id", name="uq_media_face_match"),
        Index("ix_media_face_matches_child_id", "child_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    message_id: Mapped[int] = mapped_column(Integer)
    file_id: Mapped[str] = mapped_column(String(255))
    media_type: Mapped[str] = mapped_column(String(16))  # "photo" | "video" — строка, не enum: только для отображения, не для ветвления логики
    child_id: Mapped[int] = mapped_column(ForeignKey("children.id"))
    similarity_score: Mapped[float] = mapped_column(Float)
    matched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FaceSearchAuditLog(Base):
    """Кто и когда запрашивал поиск по конкретному ребёнку — см.
    docs/COMPLIANCE.md, пункт 5: выдача всех фото ребёнка по запросу — это
    по сути выдача персональных данных, должно быть прослеживаемо, кто её
    получил. Не решает сама по себе задачу аудита (это лог, а не контроль
    доступа — доступ уже ограничен на уровне handlers.py тем, что искать
    можно только своих детей), но даёт разбираемость постфактум.
    """

    __tablename__ = "face_search_audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    requested_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    child_id: Mapped[int] = mapped_column(ForeignKey("children.id"))
    results_count: Mapped[int] = mapped_column(Integer)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# --------------------------------------------------------------------------
# Аналитика группы (продолжение)
# --------------------------------------------------------------------------

class GroupMembershipEvent(Base):
    """Событие входа/выхода участника — из него считается рост числа
    участников во времени (накопительная сумма join минус leave).

    НЕ через GroupMembership: та таблица создаётся только для OWNER (при
    /start) и ADMIN (через /promote, см. app/modules/mod_actions) — обычные
    родители/студенты строки там никогда не получают. Для графика роста
    нужен учёт ВСЕХ входов/выходов, не только тех, у кого есть особая роль.
    """

    __tablename__ = "group_membership_events"
    __table_args__ = (Index("ix_group_membership_events_group_id", "group_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    event_type: Mapped[str] = mapped_column(String(8))  # "join" | "leave"
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MemberDailyActivity(Base):
    """Сколько сообщений участник написал за конкретный день — минимальная
    единица, из которой считается и общий объём сообщений по группе за день
    (SUM по всем участникам), и топ активных участников (ORDER BY
    message_count DESC). Сознательно нет отдельной денормализованной
    "групповой" таблицы со своим message_count — было бы вторым местом,
    которое нужно держать в синхроне с этим, без реальной выгоды при
    размере групп, для которых рассчитан продукт (см. app/modules/
    group_analytics/logic.py).
    """

    __tablename__ = "member_daily_activity"
    __table_args__ = (
        UniqueConstraint("group_id", "user_id", "activity_date", name="uq_member_daily_activity"),
        Index("ix_member_daily_activity_group_date", "group_id", "activity_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    activity_date: Mapped[date] = mapped_column(Date)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
