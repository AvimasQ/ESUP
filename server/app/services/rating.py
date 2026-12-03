"""Рейтинг, стрики и достижения."""

from __future__ import annotations

from datetime import date, datetime, time as dtime
from typing import Iterable

from sqlalchemy.orm import Session

from ..constants import ATTENDED_STATUSES
from ..models import (
    Achievement,
    Attendance,
    Discipline,
    Group,
    Reward,
    ScheduleEntry,
    User,
    UserAchievement,
)


def _lesson_datetime(entry: ScheduleEntry) -> datetime:
    return datetime.combine(entry.date, entry.start_time)


def _lesson_finished(entry: ScheduleEntry, now: datetime) -> bool:
    return datetime.combine(entry.date, entry.end_time) <= now


def lessons_for_groups(
    db: Session,
    group_ids: Iterable[int],
    period: str = "all",
    discipline_id: int | None = None,
    now: datetime | None = None,
) -> list[ScheduleEntry]:
    now = now or datetime.now()
    group_ids = list(group_ids)
    if not group_ids:
        return []
    query = db.query(ScheduleEntry).filter(
        ScheduleEntry.group_id.in_(group_ids),
        ScheduleEntry.is_cancelled.is_(False),
    )
    if discipline_id:
        query = query.filter(ScheduleEntry.discipline_id == discipline_id)
    if period == "month":
        first = date(now.year, now.month, 1)
        query = query.filter(ScheduleEntry.date >= first)
    entries = query.order_by(ScheduleEntry.date, ScheduleEntry.start_time).all()
    return [entry for entry in entries if _lesson_finished(entry, now)]


def lessons_for_student(
    db: Session,
    student: User,
    period: str = "all",
    discipline_id: int | None = None,
    now: datetime | None = None,
) -> list[ScheduleEntry]:
    if not student.group_id:
        return []
    entries = lessons_for_groups(
        db, [student.group_id], period, discipline_id, now
    )
    return [entry for entry in entries if _matches_subgroup(student, entry)]


def _matches_subgroup(student: User, entry: ScheduleEntry) -> bool:
    if not entry.subgroup:
        return True
    if not student.subgroup:
        return True
    return entry.subgroup == student.subgroup


def _attendance_map(
    db: Session, lesson_ids: Iterable[int], student_ids: Iterable[int]
) -> dict[tuple[int, int], Attendance]:
    lesson_ids = list(lesson_ids)
    student_ids = list(student_ids)
    if not lesson_ids or not student_ids:
        return {}
    rows = (
        db.query(Attendance)
        .filter(
            Attendance.lesson_id.in_(lesson_ids),
            Attendance.student_id.in_(student_ids),
        )
        .all()
    )
    return {(row.lesson_id, row.student_id): row for row in rows}


def compute_stats(
    student: User,
    lessons: list[ScheduleEntry],
    att_map: dict[tuple[int, int], Attendance],
) -> dict:
    """Считает посещаемость и стрик по уже отфильтрованным парам."""
    present = late = absent = excused = 0
    current_streak = 0
    best_streak = 0
    marked = 0

    for entry in sorted(lessons, key=_lesson_datetime):
        record = att_map.get((entry.id, student.id))
        status = record.status if record else None
        if record:
            marked += 1
        if status == "excused":
            excused += 1
            # Уважительная причина не обнуляет серию, но и не увеличивает её.
            continue
        if status in ATTENDED_STATUSES:
            present += status == "present"
            late += status == "late"
            current_streak += 1
            best_streak = max(best_streak, current_streak)
        else:
            absent += 1
            current_streak = 0

    total = len(lessons)
    denominator = max(0, total - excused)
    attended = present + late
    percentage = round(attended / denominator * 100, 1) if denominator else 0.0
    return {
        "total": total,
        "marked": marked,
        "present": present,
        "late": late,
        "absent": absent,
        "excused": excused,
        "attended": attended,
        "unmarked": max(0, total - marked),
        "percentage": percentage,
        "current_streak": current_streak,
        "best_streak": best_streak,
    }


def student_stats(
    db: Session,
    student: User,
    period: str = "all",
    discipline_id: int | None = None,
    now: datetime | None = None,
) -> dict:
    lessons = lessons_for_student(db, student, period, discipline_id, now)
    att_map = _attendance_map(db, [e.id for e in lessons], [student.id])
    return compute_stats(student, lessons, att_map)


def _achievements_map(db: Session, student_ids: list[int]) -> dict[int, list]:
    if not student_ids:
        return {}
    rows = (
        db.query(UserAchievement, Achievement)
        .join(Achievement, Achievement.id == UserAchievement.achievement_id)
        .filter(UserAchievement.user_id.in_(student_ids))
        .order_by(Achievement.threshold.desc())
        .all()
    )
    result: dict[int, list] = {student_id: [] for student_id in student_ids}
    for user_achievement, achievement in rows:
        result.setdefault(user_achievement.user_id, []).append(achievement)
    return result


def leaderboard(
    db: Session,
    scope: str,
    scope_id,
    current_user: User,
    period: str = "all",
    discipline_id: int | None = None,
) -> dict:
    scope = scope or "group"
    period = period or "all"
    groups: list[Group] = []
    scope_label = ""
    discipline = db.get(Discipline, discipline_id) if discipline_id else None

    if scope == "stream":
        if current_user.role == "student" and current_user.group:
            stream = current_user.group.stream
        else:
            stream = str(scope_id) if scope_id else (
                current_user.group.stream if current_user.group else ""
            )
        groups = db.query(Group).filter(Group.stream == stream).all()
        scope_label = f"Поток {stream}" if stream else "Поток"
    elif scope == "course":
        if current_user.role == "student" and current_user.group:
            course = current_user.group.course
        elif scope_id:
            course = int(scope_id)
        else:
            course = current_user.group.course if current_user.group else 1
        groups = db.query(Group).filter(Group.course == course).all()
        scope_label = f"{course} курс"
    elif scope == "discipline":
        if current_user.role == "student" and current_user.group_id:
            groups = db.query(Group).filter(Group.id == current_user.group_id).all()
        else:
            if discipline_id:
                group_ids = [
                    row[0]
                    for row in db.query(ScheduleEntry.group_id)
                    .filter(ScheduleEntry.discipline_id == discipline_id)
                    .distinct()
                    .all()
                ]
                groups = db.query(Group).filter(Group.id.in_(group_ids)).all()
            else:
                groups = db.query(Group).all()
        scope_label = discipline.name if discipline else "Предмет"
    else:
        if current_user.role == "student" and current_user.group_id:
            group_id = current_user.group_id
        else:
            group_id = int(scope_id) if scope_id else (
                current_user.group_id
                if current_user.group_id
                else db.query(Group.id).order_by(Group.name).scalar()
            )
        group = db.get(Group, group_id) if group_id else None
        if group:
            groups = [group]
            scope_label = group.name
        else:
            scope_label = "Группа"

    group_ids = [group.id for group in groups]
    students = (
        db.query(User)
        .filter(
            User.role == "student",
            User.is_active.is_(True),
            User.group_id.in_(group_ids) if group_ids else False,
        )
        .order_by(User.full_name)
        .all()
    )
    lessons = lessons_for_groups(db, group_ids, period, discipline_id)
    att_map = _attendance_map(
        db, [entry.id for entry in lessons], [student.id for student in students]
    )
    achievements = _achievements_map(db, [student.id for student in students])

    rows = []
    for student in students:
        student_lessons = [
            entry
            for entry in lessons
            if entry.group_id == student.group_id and _matches_subgroup(student, entry)
        ]
        stats = compute_stats(student, student_lessons, att_map)
        student_achievements = achievements.get(student.id, [])
        top_achievement = student_achievements[0] if student_achievements else None
        rows.append(
            {
                "user_id": student.id,
                "full_name": student.full_name,
                "initials": "".join(
                    part[0] for part in student.full_name.split()[:2]
                ).upper(),
                "group_id": student.group_id,
                "group_name": student.group.name if student.group else None,
                "subgroup": student.subgroup,
                "is_starosta": student.is_starosta,
                "is_me": student.id == current_user.id,
                "percentage": stats["percentage"],
                "attended": stats["attended"],
                "total": stats["total"],
                "excused": stats["excused"],
                "streak": stats["current_streak"],
                "best_streak": stats["best_streak"],
                "display_emoji": student.display_emoji
                or (top_achievement.emoji if top_achievement else None),
                "display_color": student.display_color
                or (top_achievement.color if top_achievement else None),
                "achievements": [
                    {
                        "id": item.id,
                        "emoji": item.emoji,
                        "title": item.title,
                        "color": item.color,
                    }
                    for item in student_achievements[:4]
                ],
            }
        )

    rows.sort(
        key=lambda row: (-row["percentage"], -row["attended"], row["full_name"])
    )
    previous = None
    rank = 0
    for index, row in enumerate(rows, start=1):
        if previous is None or abs(row["percentage"] - previous) > 0.0001:
            rank = index
            previous = row["percentage"]
        row["rank"] = rank

    my_row = next((row for row in rows if row["is_me"]), None)
    return {
        "scope": scope,
        "scope_id": scope_id,
        "scope_label": scope_label,
        "period": period,
        "discipline_id": discipline_id,
        "discipline_name": discipline.name if discipline else None,
        "total_students": len(rows),
        "my_rank": my_row["rank"] if my_row else None,
        "my_percentage": my_row["percentage"] if my_row else None,
        "rows": rows,
    }


def achievements_for_user(db: Session, user_id: int) -> list[dict]:
    rows = (
        db.query(UserAchievement, Achievement)
        .join(Achievement, Achievement.id == UserAchievement.achievement_id)
        .filter(UserAchievement.user_id == user_id)
        .order_by(Achievement.threshold.desc(), Achievement.title)
        .all()
    )
    return [
        {
            "id": achievement.id,
            "code": achievement.code,
            "title": achievement.title,
            "description": achievement.description,
            "emoji": achievement.emoji,
            "color": achievement.color,
            "metric": achievement.metric,
            "threshold": achievement.threshold,
            "awarded_at": user_achievement.awarded_at.isoformat(),
        }
        for user_achievement, achievement in rows
    ]


def recalculate_achievements(
    db: Session, student_ids: list[int] | None = None
) -> int:
    query = db.query(User).filter(User.role == "student", User.is_active.is_(True))
    if student_ids is not None:
        query = query.filter(User.id.in_(student_ids))
    students = query.all()
    achievements = (
        db.query(Achievement).filter(Achievement.is_active.is_(True)).all()
    )
    added = 0
    for student in students:
        stats = student_stats(db, student)
        existing = {
            row[0]
            for row in db.query(UserAchievement.achievement_id)
            .filter(UserAchievement.user_id == student.id)
            .all()
        }
        for achievement in achievements:
            value = (
                stats["percentage"]
                if achievement.metric == "attendance"
                else stats["best_streak"]
            )
            if value >= achievement.threshold and achievement.id not in existing:
                db.add(
                    UserAchievement(
                        user_id=student.id, achievement_id=achievement.id
                    )
                )
                added += 1
    db.flush()
    return added


def active_rewards(db: Session) -> list[dict]:
    return [
        {
            "id": reward.id,
            "title": reward.title,
            "description": reward.description,
            "condition": reward.condition,
            "emoji": reward.emoji,
        }
        for reward in db.query(Reward)
        .filter(Reward.is_active.is_(True))
        .order_by(Reward.id)
        .all()
    ]
