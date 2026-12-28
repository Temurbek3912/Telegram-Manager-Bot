"""Тихие часы: в заданный владельцем промежуток (по умолчанию 22:00–07:00
Asia/Tashkent) сообщения от родителей/студентов удаляются, чтобы не будить
уведомлениями всю группу ради вечерней болтовни. OWNER/ADMIN/TEACHER,
команды боту (`/...`) и поиск заметок (`#...`, см. app/modules/notes) не
ограничены — та же логика exemption, что и у ModerationMiddleware для
команд (см. app/modules/moderation/middleware.py).
"""

MODULE_KEY = "quiet_hours"
