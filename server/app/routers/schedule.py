"""Расписание."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..constants import status_label
from ..db import get_db
from ..deps import get_current_user
from ..models import Attendance, ScheduleEntry, User
from ..schemas import RescheduleRequest
from ..serializers import lesson_to_dict, user_to_dict
from ..services.attendance_rules import (
    attendance_for_lesson,
    get_group_starosta,
    students_for_lesson,
    student_can_view_lesson,
)
from ..services.audit import log_audit
from ..services.schedule_edit import (
    can_reschedule_lesson,
    reschedule_lesson,
    reschedule_options,
)

router = APIRouter(tags=["schedule"])

WEEKDAYS = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье",
]
WEEKDAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def _parse_date(value: str | None, default: date | None = None) -> date:
    if value:
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise HTTPException(status_code=400, detail="Некорректная дата")
    return default or date.today()


def _query_lessons(
    db: Session,
    user: User,
    start: date,
    end: date,
    group_id: int | None = None,
    teacher_id: int | None = None,
    discipline_id: int | None = None,
):
    query = db.query(ScheduleEntry).filter(
        ScheduleEntry.date >= start,
        ScheduleEntry.date <= end,
        ScheduleEntry.is_cancelled.is_(False),
    )
    if user.role == "student":
        if teacher_id:
            query = query.filter(ScheduleEntry.teacher_id == teacher_id)
        else:
            if not user.group_id:
                return []
            query = query.filter(ScheduleEntry.group_id == user.group_id)
            if user.subgroup:
                query = query.filter(
                    or_(
                        ScheduleEntry.subgroup.is_(None),
                        ScheduleEntry.subgroup == user.subgroup,
                    )
                )
    elif user.role == "teacher":
        if teacher_id:
            query = query.filter(ScheduleEntry.teacher_id == teacher_id)
        elif group_id:
            query = query.filter(ScheduleEntry.group_id == group_id)
        else:
            query = query.filter(ScheduleEntry.teacher_id == user.id)
    else:
        if group_id:
            query = query.filter(ScheduleEntry.group_id == group_id)
        if teacher_id:
            query = query.filter(ScheduleEntry.teacher_id == teacher_id)

    if discipline_id:
        query = query.filter(ScheduleEntry.discipline_id == discipline_id)
    return query.order_by(
        ScheduleEntry.date, ScheduleEntry.start_time, ScheduleEntry.subgroup
    ).all()


@router.get("/schedule/day")
def schedule_day(
    day: str | None = Query(default=None, alias="date"),
    group_id: int | None = None,
    teacher_id: int | None = None,
    discipline_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    selected = _parse_date(day)
    entries = _query_lessons(
        db, user, selected, selected, group_id, teacher_id, discipline_id
    )
    return {
        "date": selected.isoformat(),
        "weekday": WEEKDAYS[selected.weekday()],
        "lessons": [lesson_to_dict(db, entry, user) for entry in entries],
    }


@router.get("/schedule/week")
def schedule_week(
    start: str | None = None,
    group_id: int | None = None,
    teacher_id: int | None = None,
    discipline_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    default_start = date.today() - timedelta(days=date.today().weekday())
    first = _parse_date(start, default_start)
    last = first + timedelta(days=6)
    entries = _query_lessons(
        db, user, first, last, group_id, teacher_id, discipline_id
    )
    by_date: dict[str, list] = {}
    for entry in entries:
        by_date.setdefault(entry.date.isoformat(), []).append(
            lesson_to_dict(db, entry, user)
        )
    days = []
    for offset in range(7):
        current = first + timedelta(days=offset)
        days.append(
            {
                "date": current.isoformat(),
                "weekday": WEEKDAYS[current.weekday()],
                "short": WEEKDAYS_SHORT[current.weekday()],
                "day": current.day,
                "is_today": current == date.today(),
                "lessons": by_date.get(current.isoformat(), []),
            }
        )
    return {
        "start": first.isoformat(),
        "end": last.isoformat(),
        "today": date.today().isoformat(),
        "days": days,
    }


@router.get("/schedule/month")
def schedule_month(
    year: int | None = None,
    month: int | None = None,
    group_id: int | None = None,
    teacher_id: int | None = None,
    discipline_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    today = date.today()
    year = year or today.year
    month = month or today.month
    if not (1 <= month <= 12):
        raise HTTPException(status_code=400, detail="Некорректный месяц")
    first = date(year, month, 1)
    next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    last = next_month - timedelta(days=1)
    entries = _query_lessons(
        db, user, first, last, group_id, teacher_id, discipline_id
    )
    counts: dict[str, int] = {}
    for entry in entries:
        key = entry.date.isoformat()
        counts[key] = counts.get(key, 0) + 1
    return {
        "year": year,
        "month": month,
        "first": first.isoformat(),
        "last": last.isoformat(),
        "days": counts,
    }


@router.get("/lessons/{lesson_id}")
def lesson_detail(
    lesson_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = db.get(ScheduleEntry, lesson_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Пара не найдена")
    if not student_can_view_lesson(user, entry):
        raise HTTPException(status_code=403, detail="Нет доступа к этой паре")

    payload = lesson_to_dict(db, entry, user)
    payload["teacher"] = (
        {
            "id": entry.teacher.id,
            "full_name": entry.teacher.full_name,
            "login": entry.teacher.login,
        }
        if entry.teacher
        else None
    )
    payload["group"] = {"id": entry.group.id, "name": entry.group.name}
    group_starosta = get_group_starosta(db, entry)
    payload["group_starosta"] = (
        {"id": group_starosta.id, "full_name": group_starosta.full_name}
        if group_starosta
        else None
    )

    if payload["can_view_full"]:
        att_map = attendance_for_lesson(db, entry)
        students = []
        for student in students_for_lesson(db, entry):
            record = att_map.get(student.id)
            students.append(
                {
                    "id": student.id,
                    "full_name": student.full_name,
                    "initials": "".join(
                        part[0] for part in student.full_name.split()[:2]
                    ).upper(),
                    "subgroup": student.subgroup,
                    "is_starosta": student.is_starosta,
                    "attendance_id": record.id if record else None,
                    "status": record.status if record else None,
                    "status_label": status_label(record.status)
                    if record
                    else "Не отмечено",
                    "comment": record.comment if record else None,
                    "marked_by_name": (
                        record.marked_by.full_name
                        if record and record.marked_by
                        else None
                    ),
                    "marked_at": (
                        record.marked_at.isoformat()
                        if record and record.marked_at
                        else None
                    ),
                }
            )
        payload["students"] = students
    else:
        record = (
            db.query(Attendance)
            .filter(
                Attendance.lesson_id == entry.id,
                Attendance.student_id == user.id,
            )
            .first()
        )
        payload["my_attendance"] = (
            {
                "status": record.status,
                "status_label": status_label(record.status),
                "comment": record.comment,
                "marked_at": record.marked_at.isoformat()
                if record.marked_at
                else None,
            }
            if record
            else None
        )
    return payload


@router.get("/lessons/{lesson_id}/reschedule-options")
def lesson_reschedule_options(
    lesson_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = db.get(ScheduleEntry, lesson_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Пара не найдена")
    permission = can_reschedule_lesson(entry, user)
    if not permission["allowed"]:
        raise HTTPException(
            status_code=403,
            detail=permission["reason"] or "Перенос пары недоступен",
        )
    return {
        "lesson_id": entry.id,
        "date": entry.date.isoformat(),
        "current": {
            "pair_number": entry.pair_number,
            "start_time": entry.start_time.strftime("%H:%M"),
            "end_time": entry.end_time.strftime("%H:%M"),
        },
        "options": reschedule_options(db, entry),
    }


@router.put("/lessons/{lesson_id}/reschedule")
def lesson_reschedule(
    lesson_id: int,
    payload: RescheduleRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = db.get(ScheduleEntry, lesson_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Пара не найдена")
    permission = can_reschedule_lesson(entry, user)
    if not permission["allowed"]:
        raise HTTPException(
            status_code=403,
            detail=permission["reason"] or "Перенос пары недоступен",
        )
    try:
        result = reschedule_lesson(db, entry, payload.pair_number)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    log_audit(
        db,
        user,
        action="lesson_reschedule",
        entity="schedule_entry",
        entity_id=entry.id,
        details=(
            f"{result['old']['pair_number']} пара "
            f"{result['old']['start_time']}–{result['old']['end_time']} -> "
            f"{result['new']['pair_number']} пара "
            f"{result['new']['start_time']}–{result['new']['end_time']}"
        ),
    )
    db.commit()
    return {
        "ok": True,
        "lesson": lesson_to_dict(db, entry, user),
        **result,
    }


@router.get("/teachers/{teacher_id}/schedule")
def teacher_schedule(
    teacher_id: int,
    day: str | None = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    teacher = db.get(User, teacher_id)
    if not teacher or teacher.role != "teacher":
        raise HTTPException(status_code=404, detail="Преподаватель не найден")
    selected = _parse_date(day)
    entries = _query_lessons(
        db, user, selected, selected, teacher_id=teacher_id
    )
    return {
        "teacher": user_to_dict(teacher),
        "date": selected.isoformat(),
        "weekday": WEEKDAYS[selected.weekday()],
        "lessons": [lesson_to_dict(db, entry, user) for entry in entries],
    }
