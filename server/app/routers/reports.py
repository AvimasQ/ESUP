"""Excel-отчёты и шаблоны импорта."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_roles
from ..models import User
from ..services.excel_report import build_attendance_report

router = APIRouter(prefix="/reports", tags=["reports"])


def _parse_date(value: str | None, field: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Некорректная дата: {field}")


@router.get("/attendance.xlsx")
def attendance_report(
    group_id: int | None = None,
    stream: str | None = None,
    course: int | None = None,
    teacher_id: int | None = None,
    discipline_id: int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("teacher", "admin", "tech")),
):
    start = _parse_date(date_from, "date_from")
    end = _parse_date(date_to, "date_to")
    if start and end and start > end:
        raise HTTPException(
            status_code=400, detail="Дата начала позже даты окончания"
        )
    try:
        output, filename = build_attendance_report(
            db,
            actor=user,
            group_id=group_id,
            stream=stream,
            course=course,
            teacher_id=teacher_id,
            discipline_id=discipline_id,
            date_from=start,
            date_to=end,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return StreamingResponse(
        output,
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/template/schedule.csv")
def schedule_template(
    user: User = Depends(require_roles("admin", "tech")),
):
    content = (
        "\ufeffdate,pair_number,start_time,end_time,group,discipline,"
        "teacher,room,lesson_type,subgroup\n"
        "2026-09-01,1,08:30,10:05,ИДБ-25-12,История России,Павельева Т.Ю.,,Лекция,\n"
    )
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="schedule_template.csv"'
        },
    )


@router.get("/template/students.csv")
def students_template(
    user: User = Depends(require_roles("admin", "tech")),
):
    content = (
        "\ufeffgroup,full_name,login,subgroup,is_starosta\n"
        "ИДБ-25-12,Иванов Иван Иванович,ivanov,А,0\n"
        "ИДБ-25-12,Петрова Анна Сергеевна,petrova,А,1\n"
    )
    return Response(
        content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="students_template.csv"'
        },
    )
