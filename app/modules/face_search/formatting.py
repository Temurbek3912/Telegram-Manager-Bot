from __future__ import annotations


def format_choose_child(names: list[str], language: str) -> str:
    headers = {
        "ru": "Для какого ребёнка добавляем фото?",
        "uz": "Qaysi bola uchun rasm qo'shamiz?",
        "en": "Which child is this photo for?",
    }
    return headers.get(language, headers["ru"])


def format_ask_for_photo(child_name: str, language: str) -> str:
    texts = {
        "ru": (
            f"Пришлите чёткое фото {child_name} — где хорошо виден только его/её лицо, "
            f"без посторонних (не групповое фото, лучше отдельный портрет)."
        ),
        "uz": (
            f"{child_name} uchun aniq, sifatli rasm yuboring — faqat uning yuzi ko'rinadigan, "
            f"boshqa odamlarsiz (guruh surati emas, yakka portret yaxshiroq ishlaydi)."
        ),
        "en": (
            f"Please send a clear photo of {child_name} — showing only their face, "
            f"with no one else in it (not a group photo, a single portrait works best)."
        ),
    }
    return texts.get(language, texts["ru"])


def format_consent_text(child_name: str, language: str) -> str:
    texts = {
        "ru": (
            f"🔒 Прежде чем добавить лицо {child_name} в базу для распознавания — коротко о том, что это значит:\n\n"
            f"• Само фото НЕ сохраняется — только набор чисел (вектор), вычисленный из него; "
            f"развернуть его обратно в фотографию нельзя.\n"
            f"• Этот вектор используется, чтобы находить {child_name} на фото/видео, которые появятся "
            f"в группе позже — так вы сможете искать их через поиск.\n"
            f"• Это ОТДЕЛЬНОЕ согласие от того, что вы давали при /add_child — там речь шла только об "
            f"имени и обычных фото, не о биометрии.\n"
            f"• Отозвать согласие и полностью удалить вектор можно в любой момент командой "
            f"/delete_child_data.\n"
            f"• Данные хранятся только на этом сервере, никуда во внешние сервисы не отправляются."
        ),
        "uz": (
            f"🔒 {child_name} yuzini tanib olish uchun ma'lumotlar bazasiga qo'shishdan oldin — "
            f"nima sodir bo'lishini tushunib oling:\n\n"
            f"• Rasmning o'zi SAQLANMAYDI — faqat undan hisoblangan raqamlar to'plami (vektor), "
            f"undan orqaga rasmni tiklab bo'lmaydi.\n"
            f"• Bu vektor guruhga keyinchalik yuklanadigan rasm/videolarda {child_name} borligini "
            f"aniqlash uchun ishlatiladi — shunda siz uni qidiruv orqali topa olasiz.\n"
            f"• Bu — /add_child paytidagi rozilikdan ALOHIDA rozilik: u yerda faqat ism va odatiy "
            f"rasmlarga rozilik berilgan edi, biometriyaga emas.\n"
            f"• Istalgan vaqtda /delete_child_data buyrug'i bilan vektorni butunlay o'chirish mumkin.\n"
            f"• Ma'lumotlar faqat shu serverda saqlanadi, hech qanday tashqi xizmatga yuborilmaydi."
        ),
        "en": (
            f"🔒 Before adding {child_name}'s face to the recognition database — a short summary of what this means:\n\n"
            f"• The photo itself is NOT saved — only a set of numbers (a vector) computed from it; "
            f"it cannot be turned back into a photo.\n"
            f"• This vector is used to find {child_name} in photos/videos posted in the group later — "
            f"that's what lets you search for them.\n"
            f"• This is a SEPARATE consent from the one you gave at /add_child — that one covered only "
            f"the name and ordinary photos, not biometrics.\n"
            f"• You can withdraw consent and fully delete the vector at any time with /delete_child_data.\n"
            f"• Data is stored on this server only and is never sent to any external service."
        ),
    }
    return texts.get(language, texts["ru"])


def format_enrollment_success(child_name: str, language: str) -> str:
    texts = {
        "ru": f"✅ Готово. {child_name} теперь можно найти через /find_child.",
        "uz": f"✅ Tayyor. Endi {child_name} ni /find_child orqali topish mumkin.",
        "en": f"✅ Done. You can now find {child_name} with /find_child.",
    }
    return texts.get(language, texts["ru"])


def format_enrollment_cancelled(language: str) -> str:
    texts = {
        "ru": "Отменено, ничего не сохранено.",
        "uz": "Bekor qilindi, hech narsa saqlanmadi.",
        "en": "Cancelled, nothing was saved.",
    }
    return texts.get(language, texts["ru"])


def format_no_face_detected(language: str) -> str:
    texts = {
        "ru": "Не нашёл лица на этом фото. Пришлите более чёткий снимок, где лицо хорошо видно.",
        "uz": "Bu rasmda yuz topilmadi. Yuz yaxshi ko'rinadigan aniqroq rasm yuboring.",
        "en": "Couldn't find a face in this photo. Please send a clearer picture with the face plainly visible.",
    }
    return texts.get(language, texts["ru"])


def format_multiple_faces_detected(count: int, language: str) -> str:
    texts = {
        "ru": f"На фото найдено {count} лица. Пришлите фото, где только один человек — сам ребёнок.",
        "uz": f"Rasmda {count} ta yuz topildi. Faqat bitta yuz (bolaning o'zi) bo'lgan rasm yuboring.",
        "en": f"Found {count} faces in the photo. Please send a photo with just one person — the child.",
    }
    return texts.get(language, texts["ru"])


def format_engine_unavailable(language: str) -> str:
    texts = {
        "ru": "Распознавание лиц пока не настроено на сервере — обратитесь к администратору бота.",
        "uz": "Yuzni tanib olish hali serverda sozlanmagan — bot administratoriga murojaat qiling.",
        "en": "Face recognition isn't set up on the server yet — please contact the bot administrator.",
    }
    return texts.get(language, texts["ru"])


def format_no_children_registered(language: str) -> str:
    texts = {
        "ru": "У вас нет зарегистрированных детей в этой группе. Сначала /add_child.",
        "uz": "Sizda bu guruhda ro'yxatdan o'tgan bolalar yo'q. Avval /add_child.",
        "en": "You have no registered children in this group yet. Use /add_child first.",
    }
    return texts.get(language, texts["ru"])


def format_child_not_found(name: str, language: str) -> str:
    texts = {
        "ru": f"Ребёнок «{name}» не найден среди ваших детей. Проверьте /my_children.",
        "uz": f"«{name}» ismli bola sizning bolalaringiz orasida topilmadi. /my_children ni tekshiring.",
        "en": f"No child named \u00ab{name}\u00bb found among yours. Check /my_children.",
    }
    return texts.get(language, texts["ru"])


def format_feature_globally_disabled(language: str) -> str:
    texts = {
        "ru": "Поиск по лицу ещё не готов к использованию на этом сервере.",
        "uz": "Yuz bo'yicha qidiruv bu serverda hali ishlatishga tayyor emas.",
        "en": "Face search isn't ready to use on this server yet.",
    }
    return texts.get(language, texts["ru"])


def format_module_disabled(language: str) -> str:
    texts = {
        "ru": "Модуль поиска по лицу выключен. Владелец может включить его в /settings.",
        "uz": "Yuz bo'yicha qidiruv moduli o'chirilgan. Egasi uni /settings orqali yoqishi mumkin.",
        "en": "The face search module is off. The owner can turn it on in /settings.",
    }
    return texts.get(language, texts["ru"])


def format_scanning_not_active(consented: int, total: int, language: str) -> str:
    texts = {
        "ru": (
            f"В этой группе сканирование ещё не активно: согласие получено на {consented}/{total} детей. "
            f"Как только будет на всех — включится автоматически."
        ),
        "uz": (
            f"Bu guruhda skanerlash hali faol emas: {consented}/{total} bolaga rozilik olindi. "
            f"Har bir bola uchun /enroll_face bajarilgach, avtomatik yoqiladi."
        ),
        "en": (
            f"Scanning isn't active in this group yet: consent collected for {consented}/{total} children. "
            f"It turns on automatically once every child has it."
        ),
    }
    return texts.get(language, texts["ru"])


def format_face_status(consented: int, total: int, language: str) -> str:
    if total == 0:
        texts = {
            "ru": "В этой группе пока нет зарегистрированных детей.",
            "uz": "Bu guruhda hali ro'yxatdan o'tgan bola yo'q.",
            "en": "There are no registered children in this group yet.",
        }
        return texts.get(language, texts["ru"])
    active = consented == total
    if language == "uz":
        state = "✅ FAOL" if active else "⏳ kutilmoqda"
        return f"Rozilik: {consented}/{total} bola. Skanerlash: {state}."
    if language == "en":
        state = "✅ ACTIVE" if active else "⏳ pending"
        return f"Consent: {consented}/{total} children. Scanning: {state}."
    state = "✅ АКТИВНО" if active else "⏳ ожидание"
    return f"Согласие: {consented}/{total} детей. Сканирование: {state}."


def format_search_results_header(child_name: str, count: int, range_code: str, language: str) -> str:
    suffixes = _RANGE_HEADER_SUFFIX.get(language, _RANGE_HEADER_SUFFIX["ru"])
    suffix = suffixes.get(range_code, "")
    suffix_part = f" ({suffix})" if suffix else ""
    texts = {
        "ru": f"🔎 {child_name}: найдено {count}{suffix_part}. Отправляю…",
        "uz": f"🔎 {child_name}: {count} ta topildi{suffix_part}. Yuborilmoqda…",
        "en": f"🔎 {child_name}: found {count}{suffix_part}. Sending…",
    }
    return texts.get(language, texts["ru"])


def format_data_deleted(child_name: str, language: str) -> str:
    texts = {
        "ru": f"🗑 Биометрические данные {child_name} полностью удалены.",
        "uz": f"🗑 {child_name} uchun biometrik ma'lumotlar butunlay o'chirildi.",
        "en": f"🗑 {child_name}'s biometric data has been fully deleted.",
    }
    return texts.get(language, texts["ru"])


def format_no_profile_to_delete(child_name: str, language: str) -> str:
    texts = {
        "ru": f"Для {child_name} и так не было сохранённого лица.",
        "uz": f"{child_name} uchun saqlangan yuz umuman yo'q edi.",
        "en": f"There was no saved face for {child_name} anyway.",
    }
    return texts.get(language, texts["ru"])


def format_find_usage(language: str) -> str:
    texts = {
        "ru": "Формат: /find_child Имя Фамилия (как указано в /my_children).",
        "uz": "Format: /find_child Ism Familiya (/my_children dagidek).",
        "en": "Format: /find_child First Last (exactly as in /my_children).",
    }
    return texts.get(language, texts["ru"])


def format_delete_usage(language: str) -> str:
    texts = {
        "ru": "Формат: /delete_child_data Имя Фамилия (как указано в /my_children).",
        "uz": "Format: /delete_child_data Ism Familiya (/my_children dagidek).",
        "en": "Format: /delete_child_data First Last (exactly as in /my_children).",
    }
    return texts.get(language, texts["ru"])


def format_child_no_profile(child_name: str, language: str) -> str:
    texts = {
        "ru": f"Для {child_name} ещё не добавлено лицо — сначала /enroll_face.",
        "uz": f"{child_name} uchun hali yuz qo'shilmagan — avval /enroll_face.",
        "en": f"No face has been added for {child_name} yet — use /enroll_face first.",
    }
    return texts.get(language, texts["ru"])


def format_choose_range(child_name: str, language: str) -> str:
    texts = {
        "ru": f"За какой период искать {child_name}?",
        "uz": f"{child_name} ni qaysi davr uchun qidiraylik?",
        "en": f"Search for {child_name} over what period?",
    }
    return texts.get(language, texts["ru"])


_RANGE_BUTTON_LABELS = {
    "ru": {"1d": "За сутки", "3d": "За 3 дня", "7d": "За неделю", "10d": "За 10 дней", "30d": "За месяц", "all": "За всё время"},
    "uz": {"1d": "1 kun", "3d": "3 kun", "7d": "1 hafta", "10d": "10 kun", "30d": "1 oy", "all": "Butun davr"},
    "en": {"1d": "Last day", "3d": "Last 3 days", "7d": "Last week", "10d": "Last 10 days", "30d": "Last month", "all": "All time"},
}


def format_range_button_label(range_code: str, language: str) -> str:
    labels = _RANGE_BUTTON_LABELS.get(language, _RANGE_BUTTON_LABELS["ru"])
    return labels.get(range_code, range_code)


_RANGE_HEADER_SUFFIX = {
    "ru": {"1d": "за сутки", "3d": "за 3 дня", "7d": "за неделю", "10d": "за 10 дней", "30d": "за месяц", "all": "за всё время"},
    "uz": {"1d": "so'nggi 1 kunda", "3d": "so'nggi 3 kunda", "7d": "so'nggi haftada", "10d": "so'nggi 10 kunda", "30d": "so'nggi oyda", "all": "butun davr uchun"},
    "en": {"1d": "in the last day", "3d": "in the last 3 days", "7d": "in the last week", "10d": "in the last 10 days", "30d": "in the last month", "all": "over all time"},
}


def format_no_matches_in_range(child_name: str, range_code: str, language: str) -> str:
    suffixes = _RANGE_HEADER_SUFFIX.get(language, _RANGE_HEADER_SUFFIX["ru"])
    suffix = suffixes.get(range_code, suffixes.get("all", ""))
    texts = {
        "ru": f"Ничего не найдено для {child_name} {suffix}. Попробуйте больший период — /find_child {child_name}.",
        "uz": f"{child_name} uchun {suffix} hech narsa topilmadi. Kattaroq davrni sinab ko'ring — /find_child {child_name}.",
        "en": f"Nothing found for {child_name} {suffix}. Try a wider range \u2014 /find_child {child_name}.",
    }
    return texts.get(language, texts["ru"])
