"""Правила доступа и редактирования посещаемости."""

from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from ..models import Attendance, LessonResponsible, ScheduleEntry, User


def lesson_start(entry: ScheduleEntry) -> datetime:
    return datetime.combine(entry.date, entry.start_time)


def next_lesson(db: Session, entry: ScheduleEntry) -> ScheduleEntry | None:
    return (
        db.query(ScheduleEntry)
        .filter(
            ScheduleEntry.group_id == entry.group_id,
            ScheduleEntry.is_cancelled.is_(False),
            or_(
                ScheduleEntry.date > entry.date,
                and_(
                    ScheduleEntry.date == entry.date,
                    ScheduleEntry.start_time > entry.start_time,
                ),
            ),
        )
        .order_by(ScheduleEntry.date, ScheduleEntry.start_time)
        .first()
    )


def editable_until(db: Session, entry: ScheduleEntry) -> datetime:
    nxt = next_lesson(db, entry)
    if nxt:
        return datetime.combine(nxt.date, nxt.start_time)
    # Последняя пара дня: даём возможность исправить данные до конца дня.
    return datetime.combine(entry.date, time(23, 59, 59))


def get_responsible(db: Session, entry: ScheduleEntry) -> User | None:
    row = (
        db.query(LessonResponsible)
        .filter(LessonResponsible.lesson_id == entry.id)
        .order_by(LessonResponsible.id.desc())
        .first()
    )
    return row.student if row else None


def get_group_starosta(db: Session, entry: ScheduleEntry) -> User | None:
    """Староста группы, к которой относится пара."""
    return (
        db.query(User)
        .filter(
            User.group_id == entry.group_id,
            User.role == "student",
            User.is_active.is_(True),
            User.is_starosta.is_(True),
        )
        .order_by(User.full_name)
        .first()
    )


def is_responsible(db: Session, user: User, entry: ScheduleEntry) -> bool:
    if user.role != "student":
        return False
    return (
        db.query(LessonResponsible.id)
        .filter(
            LessonResponsible.lesson_id == entry.id,
            LessonResponsible.student_id == user.id,
        )
        .first()
        is not None
    )


def students_for_lesson(db: Session, entry: ScheduleEntry) -> list[User]:
    query = db.query(User).filter(
        User.role == "student",
        User.group_id == entry.group_id,
        User.is_active.is_(True),
    )
    if entry.subgroup:
        query = query.filter(
            or_(User.subgroup == entry.subgroup, User.subgroup.is_(None))
        )
    return query.order_by(User.full_name).all()


def can_view_full_attendance(
    db: Session, user: User, entry: ScheduleEntry
) -> bool:
    if user.role in {"admin", "tech"}:
        return True
    if user.role == "teacher" and entry.teacher_id == user.id:
        return True
    return is_responsible(db, user, entry)


def can_comment_lesson(
    db: Session, user: User, entry: ScheduleEntry
) -> dict:
    """Комментарий к паре не привязан к окну редактирования посещаемости."""
    if user.role in {"admin", "tech"}:
        return {"allowed": True, "reason": None, "role_in_lesson": "admin"}
    if user.role == "teacher" and entry.teacher_id == user.id:
        return {"allowed": True, "reason": None, "role_in_lesson": "teacher"}
    if is_responsible(db, user, entry):
        return {"allowed": True, "reason": None, "role_in_lesson": "responsible"}
    return {
        "allowed": False,
        "reason": "Вы не можете комментировать эту пару",
        "role_in_lesson": None,
    }


def can_edit_lesson(
    db: Session, user: User, entry: ScheduleEntry, now: datetime | None = None
) -> dict:
    """Возвращает {allowed, reason, editable_until, role_in_lesson}."""
    now = now or datetime.now()
    deadline = editable_until(db, entry)
    start = lesson_start(entry)

    base = {
        "editable_until": deadline,
        "lesson_start": start,
        "role_in_lesson": None,
    }

    if entry.is_cancelled:
        return {**base, "allowed": False, "reason": "Пара отменена"}

    if user.role in {"admin", "tech"}:
        return {**base, "allowed": True, "reason": None, "role_in_lesson": "admin"}

    if user.role == "teacher" and entry.teacher_id == user.id:
        role = "teacher"
    elif is_responsible(db, user, entry):
        role = "responsible"
    else:
        return {
            **base,
            "allowed": False,
            "reason": "Вы не можете редактировать посещаемость этой пары",
            "role_in_lesson": None,
        }

    if now < start:
        return {
            **base,
            "allowed": False,
            "reason": "Пара ещё не началась",
            "role_in_lesson": role,
        }
    if now > deadline:
        return {
            **base,
            "allowed": False,
            "reason": "Время редактирования истекло: началась следующая пара",
            "role_in_lesson": role,
        }
    return {**base, "allowed": True, "reason": None, "role_in_lesson": role}


def attendance_for_lesson(
    db: Session, entry: ScheduleEntry
) -> dict[int, Attendance]:
    rows = db.query(Attendance).filter(Attendance.lesson_id == entry.id).all()
    return {row.student_id: row for row in rows}


def attendance_stats(
    db: Session, entry: ScheduleEntry
) -> dict:
    rows = db.query(Attendance).filter(Attendance.lesson_id == entry.id).all()
    counts = {"present": 0, "late": 0, "absent": 0, "excused": 0}
    for row in rows:
        if row.status in counts:
            counts[row.status] += 1
    total = len(students_for_lesson(db, entry))
    marked = sum(counts.values())
    return {
        "total": total,
        "marked": marked,
        "present": counts["present"],
        "late": counts["late"],
        "absent": counts["absent"],
        "excused": counts["excused"],
        "attended": counts["present"] + counts["late"],
        "unmarked": max(0, total - marked),
    }


def student_can_view_lesson(user: User, entry: ScheduleEntry) -> bool:
    if user.role in {"admin", "tech", "teacher"}:
        return True
    if user.role == "student":
        if user.group_id != entry.group_id:
            return False
        if entry.subgroup and user.subgroup and user.subgroup != entry.subgroup:
            return False
    return True
