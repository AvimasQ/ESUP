"""Общие константы приложения."""

ROLES = {
    "student": "Студент",
    "teacher": "Преподаватель",
    "admin": "Администрация",
    "tech": "Техническая роль",
}

ROLE_ORDER = ["student", "teacher", "admin", "tech"]

ATTENDANCE_STATUSES = {
    "present": "Был",
    "late": "Опоздал",
    "absent": "Не был",
    "excused": "Уважительная причина",
}

ATTENDED_STATUSES = {"present", "late"}

STATUS_SHORT = {
    "present": "Б",
    "late": "О",
    "absent": "Н",
    "excused": "У",
}

LESSON_TYPES = [
    "Лекция",
    "Семинар",
    "Лабораторная",
    "Практика",
    "Экзамен",
    "Зачёт",
    "Консультация",
    "Занятие",
]

SUBGROUPS = ["А", "Б", "В", "Г"]

# Стандартная сетка пар: (номер, начало, конец).
TIME_SLOTS = [
    (1, "08:30", "10:05"),
    (2, "10:15", "11:50"),
    (3, "12:20", "13:55"),
    (4, "14:05", "15:40"),
    (5, "15:50", "17:25"),
    (6, "18:00", "19:30"),
    (7, "19:40", "21:10"),
    (8, "21:20", "22:50"),
]

DEFAULT_PASSWORDS = {
    "student": "student123",
    "starosta": "starosta123",
    "teacher": "teacher123",
    "admin": "54321",
    "tech": "54321",
}

# Служебные аккаунты, которые нельзя удалить или понизить.
PROTECTED_LOGINS = {"tech"}


def role_label(role: str | None) -> str:
    return ROLES.get(role or "", role or "—")


def status_label(status: str | None) -> str:
    return ATTENDANCE_STATUSES.get(status or "", "Не отмечено")
