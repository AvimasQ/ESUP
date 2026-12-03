"""Администрирование, импорт и управление пользователями."""

from __future__ import annotations

import json
import uuid
from datetime import date
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import DATA_DIR, DEMO_YEAR, SAMPLE_SCHEDULE, SAMPLE_STUDENTS
from ..constants import ROLES, SUBGROUPS
from ..db import get_db
from ..deps import require_roles
from ..models import (
    Attendance,
    AuditLog,
    Discipline,
    Group,
    ImportLog,
    LessonResponsible,
    ScheduleEntry,
    User,
    UserAchievement,
)
from ..schemas import AdminUserCreate, AdminUserUpdate
from ..security import hash_password
from ..serializers import user_to_dict
from ..services.audit import log_audit
from ..services.rating import recalculate_achievements
from ..services.schedule_import import (
    import_schedule_file,
    import_students_table,
)

router = APIRouter(prefix="/admin", tags=["admin"])

UPLOAD_DIR = DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD = 25 * 1024 * 1024


def _safe_suffix(filename: str | None, allowed: set[str]) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Неподдерживаемый формат файла: {suffix or 'без расширения'}",
        )
    return suffix


async def _save_upload(file: UploadFile, allowed: set[str]) -> Path:
    suffix = _safe_suffix(file.filename, allowed)
    content = await file.read()
    if len(content) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail="Файл больше 25 МБ")
    if not content:
        raise HTTPException(status_code=400, detail="Пустой файл")
    target = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    target.write_bytes(content)
    return target


def _log_error(db: Session, filename: str, kind: str, error: str, actor: User):
    db.add(
        ImportLog(
            filename=filename,
            kind=kind,
            status="error",
            summary=json.dumps({"error": error}, ensure_ascii=False),
            created_by_id=actor.id,
        )
    )
    db.commit()


@router.get("/overview")
def overview(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    today = date.today()
    counts = {
        "users": db.query(func.count(User.id)).scalar() or 0,
        "students": db.query(func.count(User.id))
        .filter(User.role == "student")
        .scalar()
        or 0,
        "teachers": db.query(func.count(User.id))
        .filter(User.role == "teacher")
        .scalar()
        or 0,
        "groups": db.query(func.count(Group.id)).scalar() or 0,
        "disciplines": db.query(func.count(Discipline.id)).scalar() or 0,
        "lessons": db.query(func.count(ScheduleEntry.id)).scalar() or 0,
        "attendance": db.query(func.count(Attendance.id)).scalar() or 0,
        "lessons_today": db.query(func.count(ScheduleEntry.id))
        .filter(ScheduleEntry.date == today)
        .scalar()
        or 0,
    }
    last_import = (
        db.query(ImportLog).order_by(ImportLog.id.desc()).first()
    )
    return {
        "counts": counts,
        "today": today.isoformat(),
        "last_import": (
            {
                "id": last_import.id,
                "filename": last_import.filename,
                "kind": last_import.kind,
                "status": last_import.status,
                "summary": json.loads(last_import.summary)
                if last_import.summary
                else {},
                "created_at": last_import.created_at.isoformat(),
            }
            if last_import
            else None
        ),
    }


@router.post("/import/schedule")
async def import_schedule(
    file: UploadFile = File(...),
    year: int | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    target = await _save_upload(file, {".pdf", ".csv", ".xlsx", ".xlsm"})
    try:
        result = import_schedule_file(
            db,
            target,
            year or DEMO_YEAR,
            actor=user,
            filename=file.filename,
        )
        return {"ok": True, "result": result}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_error(db, file.filename or target.name, "schedule", str(exc), user)
        raise HTTPException(status_code=400, detail=f"Ошибка импорта: {exc}")
    finally:
        target.unlink(missing_ok=True)


@router.post("/import/students")
async def import_students(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    target = await _save_upload(file, {".csv", ".xlsx", ".xlsm"})
    try:
        result = import_students_table(
            db,
            target,
            actor=user,
            filename=file.filename,
        )
        return {"ok": True, "result": result}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        _log_error(db, file.filename or target.name, "students", str(exc), user)
        raise HTTPException(status_code=400, detail=f"Ошибка импорта: {exc}")
    finally:
        target.unlink(missing_ok=True)


@router.post("/import/demo/schedule")
def import_demo_schedule(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    if not SAMPLE_SCHEDULE.exists():
        raise HTTPException(
            status_code=404,
            detail="Демо-файл расписания не найден в server/data",
        )
    try:
        result = import_schedule_file(
            db,
            SAMPLE_SCHEDULE,
            DEMO_YEAR,
            actor=user,
            filename=SAMPLE_SCHEDULE.name,
        )
        return {"ok": True, "result": result}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Ошибка импорта: {exc}")


@router.post("/import/demo/students")
def import_demo_students(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    if not SAMPLE_STUDENTS.exists():
        raise HTTPException(
            status_code=404,
            detail="Демо-файл студентов не найден в server/data",
        )
    try:
        result = import_students_table(
            db,
            SAMPLE_STUDENTS,
            actor=user,
            filename=SAMPLE_STUDENTS.name,
        )
        return {"ok": True, "result": result}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Ошибка импорта: {exc}")


@router.post("/users")
def create_user(
    payload: AdminUserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("admin", "tech")),
):
    role = payload.role.strip()
    if role not in {"student", "teacher", "admin"}:
        raise HTTPException(
            status_code=400,
            detail="Можно создать студента, преподавателя или администратора",
        )
    login = payload.login.strip()
    full_name = payload.full_name.strip()
    if not login or not full_name:
        raise HTTPException(
            status_code=400, detail="Логин и ФИО обязательны"
        )
    if len(payload.password) < 6:
        raise HTTPException(
            status_code=400, detail="Пароль должен быть не короче 6 символов"
        )
    if db.query(User.id).filter(User.login == login).first():
        raise HTTPException(status_code=400, detail="Логин уже занят")

    group = None
    if role == "student" and payload.group_id is not None:
        group = db.get(Group, payload.group_id)
        if not group:
            raise HTTPException(status_code=404, detail="Группа не найдена")

    subgroup = None
    if role == "student" and payload.subgroup:
        if payload.subgroup not in SUBGROUPS:
            raise HTTPException(status_code=400, detail="Неизвестная подгруппа")
        subgroup = payload.subgroup

    is_starosta = (
        bool(payload.is_starosta) and role == "student" and group is not None
    )
    user = User(
        login=login,
        password_hash=hash_password(payload.password),
        role=role,
        full_name=full_name,
        group_id=group.id if role == "student" and group else None,
        subgroup=subgroup,
        is_starosta=is_starosta,
        is_active=bool(payload.is_active),
    )
    db.add(user)
    db.flush()

    if is_starosta and user.group_id:
        db.query(User).filter(
            User.group_id == user.group_id,
            User.id != user.id,
            User.role == "student",
        ).update({User.is_starosta: False}, synchronize_session=False)

    log_audit(
        db,
        actor,
        action="admin_user_create",
        entity="user",
        entity_id=user.id,
        details=f"login={login}, role={role}, full_name={full_name}",
    )
    db.commit()
    return user_to_dict(user)


@router.get("/users")
def list_users(
    role: str | None = None,
    group_id: int | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if group_id:
        query = query.filter(User.group_id == group_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (User.full_name.ilike(pattern)) | (User.login.ilike(pattern))
        )
    users = query.order_by(User.role, User.full_name).limit(1000).all()
    return {"users": [user_to_dict(item) for item in users]}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("admin", "tech")),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    if target.role == "tech":
        if payload.role is not None and payload.role != "tech":
            raise HTTPException(
                status_code=403,
                detail="Техническую роль нельзя изменить или отобрать",
            )
        if payload.is_active is False:
            raise HTTPException(
                status_code=403,
                detail="Техническую роль нельзя отключить",
            )
    if payload.role == "tech" and target.role != "tech":
        raise HTTPException(
            status_code=403,
            detail="Техническую роль нельзя назначить через интерфейс",
        )
    if target.id == actor.id and payload.role is not None and payload.role != target.role:
        raise HTTPException(status_code=400, detail="Нельзя изменить свою роль")
    if target.id == actor.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Нельзя отключить свой аккаунт")

    if payload.role is not None:
        if payload.role not in ROLES:
            raise HTTPException(status_code=400, detail="Неизвестная роль")
        target.role = payload.role
        if payload.role != "student":
            target.group_id = None
            target.subgroup = None
            target.is_starosta = False
    if "group_id" in payload.model_fields_set:
        if payload.group_id is None:
            target.group_id = None
        else:
            if payload.role == "teacher" or (
                payload.role is None and target.role != "student"
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Группу можно указывать только студентам",
                )
            group = db.get(Group, payload.group_id)
            if not group:
                raise HTTPException(status_code=404, detail="Группа не найдена")
            target.group_id = payload.group_id
    if "subgroup" in payload.model_fields_set:
        if not payload.subgroup:
            target.subgroup = None
        elif payload.subgroup not in SUBGROUPS:
            raise HTTPException(status_code=400, detail="Неизвестная подгруппа")
        else:
            target.subgroup = payload.subgroup
    if payload.is_starosta is not None:
        target.is_starosta = (
            payload.is_starosta
            and target.role == "student"
            and target.group_id is not None
        )
        if target.is_starosta:
            # В учебной группе должен быть один староста.
            db.query(User).filter(
                User.group_id == target.group_id,
                User.id != target.id,
                User.role == "student",
            ).update({User.is_starosta: False}, synchronize_session=False)
    if payload.is_active is not None:
        target.is_active = payload.is_active

    log_audit(
        db,
        actor,
        action="admin_user_update",
        entity="user",
        entity_id=target.id,
        details=payload.model_dump_json(),
    )
    db.commit()
    return user_to_dict(target)


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("admin", "tech")),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if target.role == "tech":
        raise HTTPException(
            status_code=403, detail="Техническую роль нельзя удалить"
        )
    if target.id == actor.id:
        raise HTTPException(status_code=400, detail="Нельзя удалить свой аккаунт")

    warnings: list[str] = []
    if target.is_starosta and target.group:
        warnings.append(
            f"Пользователь был старостой группы {target.group.name}. "
            "Назначьте нового старосту."
        )
    if target.role == "teacher":
        lesson_count = (
            db.query(func.count(ScheduleEntry.id))
            .filter(ScheduleEntry.teacher_id == target.id)
            .scalar()
            or 0
        )
        if lesson_count:
            warnings.append(
                f"У преподавателя осталось {lesson_count} пар без преподавателя."
            )
    if target.role == "student":
        attendance_count = (
            db.query(func.count(Attendance.id))
            .filter(Attendance.student_id == target.id)
            .scalar()
            or 0
        )
        if attendance_count:
            warnings.append(
                f"Вместе со студентом удалено записей посещаемости: {attendance_count}."
            )

    # Явно снимаем ссылки и удаляем связанные записи, чтобы не зависеть
    # от каскадов SQLite при удалении пользователя.
    db.query(Attendance).filter(Attendance.student_id == target.id).delete(
        synchronize_session=False
    )
    db.query(Attendance).filter(Attendance.marked_by_id == target.id).update(
        {Attendance.marked_by_id: None}, synchronize_session=False
    )
    db.query(LessonResponsible).filter(
        LessonResponsible.student_id == target.id
    ).delete(synchronize_session=False)
    db.query(LessonResponsible).filter(
        LessonResponsible.granted_by_id == target.id
    ).update(
        {LessonResponsible.granted_by_id: None}, synchronize_session=False
    )
    db.query(UserAchievement).filter(
        UserAchievement.user_id == target.id
    ).delete(synchronize_session=False)
    db.query(ScheduleEntry).filter(ScheduleEntry.teacher_id == target.id).update(
        {ScheduleEntry.teacher_id: None}, synchronize_session=False
    )
    db.query(ImportLog).filter(ImportLog.created_by_id == target.id).update(
        {ImportLog.created_by_id: None}, synchronize_session=False
    )
    db.query(AuditLog).filter(AuditLog.actor_id == target.id).update(
        {AuditLog.actor_id: None}, synchronize_session=False
    )

    log_audit(
        db,
        actor,
        action="admin_user_delete",
        entity="user",
        entity_id=target.id,
        details=f"login={target.login}, role={target.role}, full_name={target.full_name}",
    )
    db.delete(target)
    db.commit()
    return {"ok": True, "deleted_id": user_id, "warnings": warnings}


@router.get("/groups")
def list_groups(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    groups = []
    for group in db.query(Group).order_by(Group.name).all():
        students = (
            db.query(func.count(User.id))
            .filter(User.group_id == group.id, User.role == "student")
            .scalar()
            or 0
        )
        lessons = (
            db.query(func.count(ScheduleEntry.id))
            .filter(ScheduleEntry.group_id == group.id)
            .scalar()
            or 0
        )
        starosta = (
            db.query(User)
            .filter(
                User.group_id == group.id,
                User.role == "student",
                User.is_active.is_(True),
                User.is_starosta.is_(True),
            )
            .order_by(User.full_name)
            .first()
        )
        groups.append(
            {
                "id": group.id,
                "name": group.name,
                "course": group.course,
                "stream": group.stream,
                "students": students,
                "lessons": lessons,
                "starosta": (
                    {"id": starosta.id, "full_name": starosta.full_name}
                    if starosta
                    else None
                ),
            }
        )
    return {"groups": groups}


@router.get("/imports")
def list_imports(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    rows = db.query(ImportLog).order_by(ImportLog.id.desc()).limit(30).all()
    return {
        "imports": [
            {
                "id": row.id,
                "filename": row.filename,
                "kind": row.kind,
                "status": row.status,
                "summary": json.loads(row.summary) if row.summary else {},
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.post("/recalculate")
def recalculate(
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "tech")),
):
    added = recalculate_achievements(db)
    db.commit()
    return {"ok": True, "achievements_added": added}
