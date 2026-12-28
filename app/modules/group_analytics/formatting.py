from __future__ import annotations


def format_analytics_summary(
    *,
    current_members: int,
    net_change: int,
    period_days: int,
    total_messages: int,
    average_per_day: float,
    top_active: list[tuple[str, int]],
    language: str,
) -> str:
    sign = "+" if net_change >= 0 else ""  # net_change сам несёт минус, плюс добавляем только для положительных/нуля

    if language == "uz":
        lines = [
            f"📊 Guruh statistikasi (oxirgi {period_days} kun):",
            f"👥 Hozir: {current_members} ishtirokchi ({sign}{net_change} shu davrda)",
            f"💬 Xabarlar: {total_messages} (kuniga o'rtacha {average_per_day:.1f})",
        ]
        if top_active:
            lines.append("🏆 Eng faol:")
            for i, (name, count) in enumerate(top_active, start=1):
                lines.append(f"  {i}. {name} — {count}")
        return "\n".join(lines)

    if language == "en":
        lines = [
            f"📊 Group stats (last {period_days} days):",
            f"👥 Now: {current_members} members ({sign}{net_change} this period)",
            f"💬 Messages: {total_messages} ({average_per_day:.1f}/day on average)",
        ]
        if top_active:
            lines.append("🏆 Most active:")
            for i, (name, count) in enumerate(top_active, start=1):
                lines.append(f"  {i}. {name} — {count}")
        return "\n".join(lines)

    lines = [
        f"📊 Статистика группы (последние {period_days} дн.):",
        f"👥 Сейчас: {current_members} участников ({sign}{net_change} за период)",
        f"💬 Сообщений: {total_messages} (в среднем {average_per_day:.1f} в день)",
    ]
    if top_active:
        lines.append("🏆 Самые активные:")
        for i, (name, count) in enumerate(top_active, start=1):
            lines.append(f"  {i}. {name} — {count}")
    return "\n".join(lines)


def format_no_data(period_days: int, language: str) -> str:
    texts = {
        "ru": f"За последние {period_days} дн. пока нет данных — бот только начал отслеживать активность.",
        "uz": f"Oxirgi {period_days} kunda faollik haqida ma'lumot yo'q — bot hali kuzatishni boshlamagan.",
        "en": f"No data for the last {period_days} days yet — the bot has only just started tracking activity.",
    }
    return texts.get(language, texts["ru"])


def format_module_disabled(language: str) -> str:
    texts = {
        "ru": "Модуль аналитики выключен. Владелец может включить его в /settings.",
        "uz": "Analitika moduli o'chirilgan. Egasi uni /settings orqali yoqishi mumkin.",
        "en": "The analytics module is off. The owner can turn it on in /settings.",
    }
    return texts.get(language, texts["ru"])


def format_only_moderators(language: str) -> str:
    texts = {
        "ru": "Статистика доступна только владельцу и админам группы.",
        "uz": "Statistika faqat guruh egasi va adminlariga mavjud.",
        "en": "Stats are only available to the group's owner and admins.",
    }
    return texts.get(language, texts["ru"])
