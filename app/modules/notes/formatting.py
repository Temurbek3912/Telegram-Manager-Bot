from __future__ import annotations


def format_note_saved(key: str, language: str) -> str:
    texts = {
        "ru": f"✅ Заметка #{key} сохранена.",
        "uz": f"✅ #{key} eslatmasi saqlandi.",
        "en": f"✅ Note #{key} saved.",
    }
    return texts.get(language, texts["ru"])


def format_note_removed(key: str, language: str) -> str:
    texts = {
        "ru": f"🗑 Заметка #{key} удалена.",
        "uz": f"🗑 #{key} eslatmasi o'chirildi.",
        "en": f"🗑 Note #{key} removed.",
    }
    return texts.get(language, texts["ru"])


def format_note_not_found(key: str, language: str) -> str:
    texts = {
        "ru": f"Заметки #{key} нет.",
        "uz": f"#{key} eslatmasi topilmadi.",
        "en": f"There's no #{key} note.",
    }
    return texts.get(language, texts["ru"])


def format_invalid_note_args(language: str) -> str:
    texts = {
        "ru": "Формат: /note_add ключ | текст, например /note_add меню | Сегодня на обед плов.",
        "uz": "Format: /note_add kalit | matn, masalan /note_add menyu | Bugun tushlikka osh.",
        "en": "Format: /note_add key | text, e.g. /note_add menu | Today's lunch is pilaf.",
    }
    return texts.get(language, texts["ru"])


def format_notes_list(keys: list[str], language: str) -> str:
    if not keys:
        empty = {
            "ru": "Заметок пока нет.",
            "uz": "Hozircha eslatmalar yo'q.",
            "en": "No notes yet.",
        }
        return empty.get(language, empty["ru"])
    headers = {
        "ru": "📌 Доступные заметки:",
        "uz": "📌 Mavjud eslatmalar:",
        "en": "📌 Available notes:",
    }
    header = headers.get(language, headers["ru"])
    body = " ".join(f"#{key}" for key in sorted(keys))
    return f"{header}\n{body}"


def format_only_content_managers(language: str) -> str:
    texts = {
        "ru": "Добавлять/удалять заметки может владелец, админ или учитель группы.",
        "uz": "Eslatmalarni faqat guruh egasi, admini yoki o'qituvchisi qo'sha/o'chira oladi.",
        "en": "Only the group's owner, admins, or teachers can add or remove notes.",
    }
    return texts.get(language, texts["ru"])


def format_module_disabled(language: str) -> str:
    texts = {
        "ru": "Модуль заметок выключен. Владелец может включить его в /settings.",
        "uz": "Eslatmalar moduli o'chirilgan. Egasi uni /settings orqali yoqishi mumkin.",
        "en": "The notes module is off. The owner can turn it on in /settings.",
    }
    return texts.get(language, texts["ru"])
