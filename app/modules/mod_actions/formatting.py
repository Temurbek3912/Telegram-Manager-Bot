"""Форматирование текстов mod_actions. Отдельно от handlers.py по той же
причине, что и everywhere else в проекте — тестируемость без aiogram.
"""
from __future__ import annotations

from datetime import timedelta


def _pluralize_ru(count: int, one: str, few: str, many: str) -> str:
    """Стандартное русское склонение по числу — count==1 в format_warn_*
    почти не встречается (порог по умолчанию 3), но раз пишем текст на
    русском для людей, лучше сделать правильно, чем правдоподобно: "21
    предупреждение", а не "21 предупреждений"."""
    if count % 10 == 1 and count % 100 != 11:
        return one
    if 2 <= count % 10 <= 4 and not (12 <= count % 100 <= 14):
        return few
    return many


def _fmt_duration(duration: timedelta, language: str) -> str:
    total_minutes = int(duration.total_seconds() // 60)
    if total_minutes % (24 * 60) == 0 and total_minutes >= 24 * 60:
        value, unit_ru, unit_uz, unit_en = total_minutes // (24 * 60), "дн.", "kun", "d"
    elif total_minutes % 60 == 0:
        value, unit_ru, unit_uz, unit_en = total_minutes // 60, "ч.", "soat", "h"
    else:
        value, unit_ru, unit_uz, unit_en = total_minutes, "мин.", "daqiqa", "min"
    if language == "uz":
        return f"{value} {unit_uz}"
    if language == "en":
        return f"{value} {unit_en}"
    return f"{value} {unit_ru}"


def format_warn_confirmation(target_name: str, count: int, threshold: int, language: str) -> str:
    texts = {
        "ru": f"⚠️ {target_name} предупреждён ({count}/{threshold}).",
        "uz": f"⚠️ {target_name} ogohlantirildi ({count}/{threshold}).",
        "en": f"⚠️ {target_name} has been warned ({count}/{threshold}).",
    }
    return texts.get(language, texts["ru"])


def format_auto_mute_notice(target_name: str, duration: timedelta, language: str) -> str:
    when = _fmt_duration(duration, language)
    texts = {
        "ru": f"🔇 {target_name} автоматически замьючен на {when} — исчерпан лимит предупреждений.",
        "uz": f"🔇 {target_name} {when} davomida avtomatik ravishda ovozsiz qilindi (ogohlantirishlar chegarasi).",
        "en": f"🔇 {target_name} was automatically muted for {when} — warning limit reached.",
    }
    return texts.get(language, texts["ru"])


def format_mute_confirmation(target_name: str, duration: timedelta, language: str) -> str:
    when = _fmt_duration(duration, language)
    texts = {
        "ru": f"🔇 {target_name} замьючен на {when}.",
        "uz": f"🔇 {target_name} {when} davomida ovozsiz qilindi.",
        "en": f"🔇 {target_name} has been muted for {when}.",
    }
    return texts.get(language, texts["ru"])


def format_unmute_confirmation(target_name: str, language: str) -> str:
    texts = {
        "ru": f"🔊 {target_name} снова может писать.",
        "uz": f"🔊 {target_name} endi yoza oladi.",
        "en": f"🔊 {target_name} can send messages again.",
    }
    return texts.get(language, texts["ru"])


def format_ban_confirmation(target_name: str, language: str) -> str:
    texts = {
        "ru": f"⛔️ {target_name} удалён из группы.",
        "uz": f"⛔️ {target_name} guruhdan chiqarildi.",
        "en": f"⛔️ {target_name} has been removed from the group.",
    }
    return texts.get(language, texts["ru"])


def format_unban_confirmation(target_name: str, language: str) -> str:
    texts = {
        "ru": f"✅ {target_name} может снова вступить в группу.",
        "uz": f"✅ {target_name} qayta qo'shilishi mumkin.",
        "en": f"✅ {target_name} can rejoin the group.",
    }
    return texts.get(language, texts["ru"])


def format_warnings_summary(target_name: str, count: int, language: str) -> str:
    if count == 0:
        texts = {
            "ru": f"{target_name}: предупреждений нет.",
            "uz": f"{target_name}: ogohlantirishlar yo'q.",
            "en": f"{target_name}: no warnings.",
        }
        return texts.get(language, texts["ru"])
    if language == "uz":
        return f"{target_name}: {count} ta ogohlantirish."
    if language == "en":
        word = "warning" if count == 1 else "warnings"
        return f"{target_name}: {count} {word}."
    word = _pluralize_ru(count, "предупреждение", "предупреждения", "предупреждений")
    return f"{target_name}: {count} {word}."


def format_warnings_reset(target_name: str, language: str) -> str:
    texts = {
        "ru": f"🧹 Предупреждения {target_name} сброшены.",
        "uz": f"🧹 {target_name} uchun ogohlantirishlar tozalandi.",
        "en": f"🧹 Warnings for {target_name} have been reset.",
    }
    return texts.get(language, texts["ru"])


def format_promoted(target_name: str, language: str) -> str:
    texts = {
        "ru": f"✅ {target_name} назначен модератором (ADMIN).",
        "uz": f"✅ {target_name} moderator (ADMIN) qilindi.",
        "en": f"✅ {target_name} has been made a moderator (ADMIN).",
    }
    return texts.get(language, texts["ru"])


def format_demoted(target_name: str, language: str) -> str:
    texts = {
        "ru": f"{target_name} больше не модератор.",
        "uz": f"{target_name} moderator emas endi.",
        "en": f"{target_name} is no longer a moderator.",
    }
    return texts.get(language, texts["ru"])


def format_reply_required(language: str) -> str:
    texts = {
        "ru": "Команду нужно использовать ОТВЕТОМ на сообщение нужного участника.",
        "uz": "Bu buyruqni kerakli ishtirokchining xabariga JAVOB sifatida yuboring.",
        "en": "This command must be used as a REPLY to the target member's message.",
    }
    return texts.get(language, texts["ru"])


def format_not_moderator(language: str) -> str:
    texts = {
        "ru": "У тебя нет прав модератора в этой группе.",
        "uz": "Sizda bu guruhda moderator huquqi yo'q.",
        "en": "You don't have moderator rights in this group.",
    }
    return texts.get(language, texts["ru"])


def format_only_owner(language: str) -> str:
    texts = {
        "ru": "Назначать модераторов может только владелец группы.",
        "uz": "Moderator faqat guruh egasi tomonidan tayinlanadi.",
        "en": "Only the group owner can appoint moderators.",
    }
    return texts.get(language, texts["ru"])


def format_rank_too_low(language: str) -> str:
    texts = {
        "ru": "Нельзя применить это действие к участнику с равным или более высоким рангом.",
        "uz": "Bu amalni teng yoki yuqoriroq lavozimdagi ishtirokchiga qo'llab bo'lmaydi.",
        "en": "This action can't be applied to a member with an equal or higher rank.",
    }
    return texts.get(language, texts["ru"])


def format_cannot_target_self(language: str) -> str:
    texts = {
        "ru": "Нельзя применить это к самому себе.",
        "uz": "Buni o'zingizga qo'llay olmaysiz.",
        "en": "You can't apply this to yourself.",
    }
    return texts.get(language, texts["ru"])


def format_invalid_duration(language: str) -> str:
    texts = {
        "ru": "Не понял длительность. Формат: число + m/h/d, например 30m, 2h, 1d.",
        "uz": "Davomiylik tushunarsiz. Format: raqam + m/h/d, masalan 30m, 2h, 1d.",
        "en": "Couldn't parse the duration. Format: number + m/h/d, e.g. 30m, 2h, 1d.",
    }
    return texts.get(language, texts["ru"])


def format_module_disabled(language: str) -> str:
    texts = {
        "ru": "Модуль ручной модерации выключен. Владелец может включить его в /settings.",
        "uz": "Qo'lda moderatsiya moduli o'chirilgan. Egasi uni /settings orqali yoqishi mumkin.",
        "en": "The manual moderation module is off. The owner can turn it on in /settings.",
    }
    return texts.get(language, texts["ru"])


def format_already_moderator(target_name: str, language: str) -> str:
    texts = {
        "ru": f"{target_name} уже модератор.",
        "uz": f"{target_name} allaqachon moderator.",
        "en": f"{target_name} is already a moderator.",
    }
    return texts.get(language, texts["ru"])


def format_not_an_admin(target_name: str, language: str) -> str:
    texts = {
        "ru": f"{target_name} не модератор — понижать нечего.",
        "uz": f"{target_name} moderator emas — pasaytirish uchun hech narsa yo'q.",
        "en": f"{target_name} isn't a moderator — nothing to demote.",
    }
    return texts.get(language, texts["ru"])
