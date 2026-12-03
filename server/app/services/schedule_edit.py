"""Перенос пары преподавателем в пределах будущего учебного дня."""

from __future__ import annotations

from datetime import date, time

from sqlalchemy.orm import Session

from ..constants import TIME_SLOTS
from ..models import ScheduleEntry, User


def _slot(pair_number: int):
    return next((slot for slot in TIME_SLOTS if slot[0] == pair_number), None)


def _overlaps(start: time, end: time, other_start: time, other_end: time) -> bool:
    return start < other_end and end > other_start


def _subgroups_overlap(first: str | None, second: str | None) -> bool:
    """Пара для всей группы пересекается с любой подгруппой."""
    return not (first and second and first != second)


def _room_key(value: str | None) -> str:
    return (value or "").strip().casefold()


def can_reschedule_lesson(
    entry: ScheduleEntry, user: User, today: date | None = None
) -> dict:
    today = today or date.today()
    if entry.is_cancelled:
        return {"allowed": False, "reason": "Пара отменена"}
    is_admin_like = user.role in {"admin", "tech"}
    is_owner = user.role == "teacher" and entry.teacher_id == user.id
    if not is_admin_like and not is_owner:
        return {
            "allowed": False,
            "reason": (
                "Переносить пару может преподаватель, который её ведёт, "
                "администрация или техроль"
            ),
        }
    if entry.date <= today:
        return {
            "allowed": False,
            "reason": "Перенести пару можно только на будущий день",
        }
    return {"allowed": True, "reason": None}


def _conflict_reason(
    db: Session,
    entry: ScheduleEntry,
    start: time,
    end: time,
) -> str | None:
    """Проверяет группу, преподавателя и аудиторию на выбранном слоте."""
    others = (
        db.query(ScheduleEntry)
        .filter(
            ScheduleEntry.date == entry.date,
            ScheduleEntry.is_cancelled.is_(False),
            ScheduleEntry.id != entry.id,
        )
        .all()
    )
    room_key = _room_key(entry.room)

    for other in others:
        if not _overlaps(start, end, other.start_time, other.end_time):
            continue
        if other.group_id == entry.group_id and _subgroups_overlap(
            entry.subgroup, other.subgroup
        ):
            return f"У группы уже есть пара: {other.discipline.name}"
        if (
            entry.teacher_id is not None
            and other.teacher_id == entry.teacher_id
        ):
            return f"Преподаватель уже ведёт пару: {other.discipline.name}"
        if room_key and _room_key(other.room) == room_key:
            return f"Аудитория {entry.room} уже занята"
    return None


def reschedule_options(db: Session, entry: ScheduleEntry) -> list[dict]:
    options = []
    for pair_number, start_raw, end_raw in TIME_SLOTS:
        start = time.fromisoformat(start_raw)
        end = time.fromisoformat(end_raw)
        current = entry.pair_number == pair_number and entry.start_time == start
        reason = None if current else _conflict_reason(db, entry, start, end)
        options.append(
            {
                "pair_number": pair_number,
                "start_time": start_raw,
                "end_time": end_raw,
                "available": reason is None,
                "current": current,
                "reason": reason,
            }
        )
    return options


def reschedule_lesson(
    db: Session, entry: ScheduleEntry, pair_number: int
) -> dict:
    slot = _slot(pair_number)
    if slot is None:
        raise ValueError("Неизвестный номер пары")
    _, start_raw, end_raw = slot
    start = time.fromisoformat(start_raw)
    end = time.fromisoformat(end_raw)
    if entry.pair_number == pair_number and entry.start_time == start:
        raise ValueError("Пара уже стоит на это время")
    reason = _conflict_reason(db, entry, start, end)
    if reason:
        raise ValueError(reason)

    old = {
        "pair_number": entry.pair_number,
        "start_time": entry.start_time.strftime("%H:%M"),
        "end_time": entry.end_time.strftime("%H:%M"),
    }
    entry.pair_number = pair_number
    entry.start_time = start
    entry.end_time = end
    return {
        "old": old,
        "new": {
            "pair_number": pair_number,
            "start_time": start_raw,
            "end_time": end_raw,
        },
    }
