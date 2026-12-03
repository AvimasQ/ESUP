"""Справочники для клиента."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..constants import ATTENDANCE_STATUSES, LESSON_TYPES, ROLES, SUBGROUPS
from ..db import get_db
from ..deps import get_current_user
from ..models import Discipline, Group, User

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("")
def meta(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    groups = []
    for group in db.query(Group).order_by(Group.name).all():
        count = (
            db.query(func.count(User.id))
            .filter(User.group_id == group.id, User.role == "student")
            .scalar()
        )
        groups.append(
            {
                "id": group.id,
                "name": group.name,
                "course": group.course,
                "stream": group.stream,
                "students": count or 0,
            }
        )
    teachers = [
        {"id": teacher.id, "full_name": teacher.full_name, "login": teacher.login}
        for teacher in db.query(User)
        .filter(User.role == "teacher", User.is_active.is_(True))
        .order_by(User.full_name)
        .all()
    ]
    disciplines = [
        {"id": item.id, "name": item.name}
        for item in db.query(Discipline).order_by(Discipline.name).all()
    ]
    return {
        "today": date.today().isoformat(),
        "roles": ROLES,
        "statuses": [
            {"value": value, "label": label}
            for value, label in ATTENDANCE_STATUSES.items()
        ],
        "lesson_types": LESSON_TYPES,
        "subgroups": SUBGROUPS,
        "groups": groups,
        "teachers": teachers,
        "disciplines": disciplines,
        "streams": sorted({group["stream"] for group in groups if group["stream"]}),
        "courses": sorted({group["course"] for group in groups if group["course"]}),
    }
