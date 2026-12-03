"""Преобразование моделей в словари для API."""

from __future__ import annotations

from sqlalchemy.orm import Session

from .constants import role_label, status_label
from .models import Achievement, Attendance, ScheduleEntry, User
from .services.attendance_rules import (
    attendance_stats,
    can_comment_lesson,
    can_edit_lesson,
    can_view_full_attendance,
    get_responsible,
)
from .services.schedule_edit import can_reschedule_lesson


def initials(full_name: str) -> str:
    parts = [p for p in full_name.split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[1][0]).upper()


def user_to_dict(user: User) -> dict:
    group = user.group
    return {
        "id": user.id,
        "login": user.login,
        "full_name": user.full_name,
        "role": user.role,
        "role_label": role_label(user.role),
        "group_id": user.group_id,
        "group_name": group.name if group else None,
        "course": group.course if group else None,
        "stream": group.stream if group else None,
        "subgroup": user.subgroup,
        "is_starosta": user.is_starosta,
        "is_active": user.is_active,
        "display_emoji": user.display_emoji,
        "display_color": user.display_color,
        "initials": initials(user.full_name),
    }


def achievement_to_dict(achievement: Achievement, awarded_at=None) -> dict:
    return {
        "id": achievement.id,
        "code": achievement.code,
        "title": achievement.title,
        "description": achievement.description,
        "emoji": achievement.emoji,
        "color": achievement.color,
        "metric": achievement.metric,
        "threshold": achievement.threshold,
        "awarded_at": awarded_at.isoformat() if awarded_at else None,
    }


def lesson_to_dict(db: Session, entry: ScheduleEntry, user: User) -> dict:
    full = can_view_full_attendance(db, user, entry)
    edit = can_edit_lesson(db, user, entry)
    comment = can_comment_lesson(db, user, entry)
    reschedule = can_reschedule_lesson(entry, user)
    responsible = get_responsible(db, entry)
    my_record = (
        db.query(Attendance)
        .filter(
            Attendance.lesson_id == entry.id,
            Attendance.student_id == user.id,
        )
        .first()
    )
    payload = {
        "id": entry.id,
        "date": entry.date.isoformat(),
        "pair_number": entry.pair_number,
        "start_time": entry.start_time.strftime("%H:%M"),
        "end_time": entry.end_time.strftime("%H:%M"),
        "discipline": entry.discipline.name,
        "discipline_id": entry.discipline_id,
        "teacher_id": entry.teacher_id,
        "teacher_name": entry.teacher.full_name if entry.teacher else None,
        "group_id": entry.group_id,
        "group_name": entry.group.name,
        "room": entry.room,
        "lesson_type": entry.lesson_type,
        "subgroup": entry.subgroup,
        "comment": entry.comment,
        "is_cancelled": entry.is_cancelled,
        "can_edit": edit["allowed"],
        "edit_reason": edit["reason"],
        "editable_until": edit["editable_until"].isoformat(),
        "lesson_start": edit["lesson_start"].isoformat(),
        "role_in_lesson": edit["role_in_lesson"],
        "can_comment": comment["allowed"],
        "comment_reason": comment["reason"],
        "comment_role": comment["role_in_lesson"],
        "can_reschedule": reschedule["allowed"],
        "reschedule_reason": reschedule["reason"],
        "can_view_full": full,
        "responsible": (
            {"id": responsible.id, "full_name": responsible.full_name}
            if responsible
            else None
        ),
        "my_status": my_record.status if my_record else None,
        "my_status_label": status_label(my_record.status) if my_record else "Не отмечено",
        "my_comment": my_record.comment if my_record else None,
    }
    if full:
        payload["attendance_summary"] = attendance_stats(db, entry)
    return payload
