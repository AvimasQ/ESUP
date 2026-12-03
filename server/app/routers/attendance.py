"""Отметка посещаемости, комментарии и дежурные (старосты)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..constants import ATTENDANCE_STATUSES, status_label
from ..db import get_db
from ..deps import get_current_user
from ..models import Attendance, LessonResponsible, ScheduleEntry, User
from ..schemas import AttendanceSave, CommentRequest, ResponsibleRequest
from ..services.attendance_rules import (
    attendance_for_lesson,
    attendance_stats,
    can_comment_lesson,
    can_edit_lesson,
    can_view_full_attendance,
    get_group_starosta,
    get_responsible,
    students_for_lesson,
    student_can_view_lesson,
)
from ..services.audit import log_audit
from ..services.rating import recalculate_achievements

router = APIRouter(tags=["attendance"])


def _entry_or_404(db: Session, lesson_id: int) -> ScheduleEntry:
    entry = db.get(ScheduleEntry, lesson_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Пара не найдена")
    return entry


def _edit_guard(db: Session, entry: ScheduleEntry, user: User) -> dict:
    permission = can_edit_lesson(db, user, entry)
    if not permission["allowed"]:
        raise HTTPException(
            status_code=403,
            detail=permission["reason"] or "Редактирование недоступно",
        )
    return permission


@router.get("/lessons/{lesson_id}/attendance")
def get_attendance(
    lesson_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = _entry_or_404(db, lesson_id)
    if not student_can_view_lesson(user, entry):
        raise HTTPException(status_code=403, detail="Нет доступа к этой паре")
    full = can_view_full_attendance(db, user, entry)
    if full:
        att_map = attendance_for_lesson(db, entry)
        return {
            "lesson_id": entry.id,
            "can_view_full": True,
            "students": [
                {
                    "id": student.id,
                    "full_name": student.full_name,
                    "subgroup": student.subgroup,
                    "status": att_map.get(student.id).status
                    if att_map.get(student.id)
                    else None,
                    "status_label": status_label(att_map.get(student.id).status)
                    if att_map.get(student.id)
                    else "Не отмечено",
                    "comment": att_map.get(student.id).comment
                    if att_map.get(student.id)
                    else None,
                }
                for student in students_for_lesson(db, entry)
            ],
            "summary": attendance_stats(db, entry),
        }
    record = (
        db.query(Attendance)
        .filter(
            Attendance.lesson_id == entry.id,
            Attendance.student_id == user.id,
        )
        .first()
    )
    return {
        "lesson_id": entry.id,
        "can_view_full": False,
        "my": {
            "status": record.status if record else None,
            "status_label": status_label(record.status) if record else "Не отмечено",
            "comment": record.comment if record else None,
        },
    }


@router.put("/lessons/{lesson_id}/attendance")
def save_attendance(
    lesson_id: int,
    payload: AttendanceSave,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = _entry_or_404(db, lesson_id)
    _edit_guard(db, entry, user)
    allowed = {student.id: student for student in students_for_lesson(db, entry)}
    now = datetime.now()
    affected: list[int] = []

    for item in payload.items:
        if item.student_id not in allowed:
            raise HTTPException(
                status_code=400,
                detail=f"Студент {item.student_id} не относится к этой паре",
            )
        if item.status not in ATTENDANCE_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"Неизвестный статус: {item.status}",
            )
        record = (
            db.query(Attendance)
            .filter(
                Attendance.lesson_id == entry.id,
                Attendance.student_id == item.student_id,
            )
            .first()
        )
        if not record:
            record = Attendance(
                lesson_id=entry.id,
                student_id=item.student_id,
                marked_at=now,
            )
            db.add(record)
        record.status = item.status
        record.comment = item.comment or None
        record.marked_by_id = user.id
        record.marked_at = now
        record.updated_at = now
        affected.append(item.student_id)

    if not affected:
        raise HTTPException(status_code=400, detail="Нет данных для сохранения")

    log_audit(
        db,
        user,
        action="attendance_save",
        entity="schedule_entry",
        entity_id=entry.id,
        details=f"statuses={len(payload.items)}",
    )
    db.flush()
    added = recalculate_achievements(db, affected)
    db.commit()

    return {
        "ok": True,
        "summary": attendance_stats(db, entry),
        "achievements_added": added,
    }


@router.post("/lessons/{lesson_id}/comment")
def set_comment(
    lesson_id: int,
    payload: CommentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = _entry_or_404(db, lesson_id)
    permission = can_comment_lesson(db, user, entry)
    if not permission["allowed"]:
        raise HTTPException(
            status_code=403,
            detail=permission["reason"] or "Комментирование недоступно",
        )
    entry.comment = (payload.comment or "").strip() or None
    log_audit(
        db,
        user,
        action="lesson_comment",
        entity="schedule_entry",
        entity_id=entry.id,
        details=(entry.comment or "")[:500],
    )
    db.commit()
    return {"ok": True, "comment": entry.comment}


@router.put("/lessons/{lesson_id}/responsible")
def set_responsible(
    lesson_id: int,
    payload: ResponsibleRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    entry = _entry_or_404(db, lesson_id)
    if user.role not in {"admin", "tech"} and not (
        user.role == "teacher" and entry.teacher_id == user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="Назначать дежурного (старосту) может преподаватель или администрация",
        )

    db.query(LessonResponsible).filter(
        LessonResponsible.lesson_id == entry.id
    ).delete(synchronize_session=False)

    if payload.student_id is not None:
        allowed = {student.id for student in students_for_lesson(db, entry)}
        starosta = get_group_starosta(db, entry)
        if starosta:
            allowed.add(starosta.id)
        if payload.student_id not in allowed:
            raise HTTPException(
                status_code=400,
                detail="Студент не относится к этой паре или группе",
            )
        db.add(
            LessonResponsible(
                lesson_id=entry.id,
                student_id=payload.student_id,
                granted_by_id=user.id,
            )
        )
    log_audit(
        db,
        user,
        action="lesson_responsible",
        entity="schedule_entry",
        entity_id=entry.id,
        details=f"student_id={payload.student_id}",
    )
    db.commit()
    responsible = get_responsible(db, entry)
    return {
        "ok": True,
        "responsible": (
            {"id": responsible.id, "full_name": responsible.full_name}
            if responsible
            else None
        ),
    }
