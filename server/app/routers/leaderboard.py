"""Рейтинг, достижения и личная статистика."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Achievement, ScheduleEntry, User, UserAchievement
from ..schemas import DisplayUpdate
from ..serializers import achievement_to_dict, lesson_to_dict, user_to_dict
from ..services.attendance_rules import attendance_stats
from ..services.rating import (
    achievements_for_user,
    active_rewards,
    leaderboard,
    student_stats,
)

router = APIRouter(tags=["rating"])


def _student_lessons_query(db: Session, user: User):
    query = db.query(ScheduleEntry).filter(
        ScheduleEntry.group_id == user.group_id,
        ScheduleEntry.is_cancelled.is_(False),
    )
    if user.subgroup:
        query = query.filter(
            or_(
                ScheduleEntry.subgroup.is_(None),
                ScheduleEntry.subgroup == user.subgroup,
            )
        )
    return query


@router.get("/leaderboard")
def get_leaderboard(
    scope: str = Query(default="group"),
    scope_id: str | None = None,
    period: str = Query(default="all"),
    discipline_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if scope not in {"group", "stream", "course", "discipline"}:
        raise HTTPException(status_code=400, detail="Неизвестный разрез рейтинга")
    if period not in {"all", "month"}:
        raise HTTPException(status_code=400, detail="Неизвестный период")
    return leaderboard(
        db,
        scope=scope,
        scope_id=scope_id,
        current_user=user,
        period=period,
        discipline_id=discipline_id,
    )


@router.get("/me/stats")
def my_stats(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    today = date.today()
    now = datetime.now()
    payload = {
        "user": user_to_dict(user),
        "today": today.isoformat(),
        "rewards": active_rewards(db),
    }

    if user.role == "student":
        overall = student_stats(db, user)
        rank = leaderboard(db, "group", user.group_id, user, "all")
        today_query = _student_lessons_query(db, user).filter(
            ScheduleEntry.date == today
        )
        today_lessons = [
            lesson_to_dict(db, entry, user)
            for entry in today_query.order_by(ScheduleEntry.start_time).all()
        ]
        next_entry = (
            _student_lessons_query(db, user)
            .filter(
                or_(
                    ScheduleEntry.date > today,
                    (
                        (ScheduleEntry.date == today)
                        & (ScheduleEntry.start_time >= now.time())
                    ),
                )
            )
            .order_by(ScheduleEntry.date, ScheduleEntry.start_time)
            .first()
        )
        payload.update(
            {
                "role_stats": "student",
                "overall": overall,
                "rank": {
                    "rank": rank["my_rank"],
                    "total": rank["total_students"],
                    "scope": "group",
                    "scope_label": rank["scope_label"],
                },
                "achievements": achievements_for_user(db, user.id),
                "today_lessons": today_lessons,
                "next_lesson": lesson_to_dict(db, next_entry, user)
                if next_entry
                else None,
            }
        )
        return payload

    if user.role == "teacher":
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        own = db.query(ScheduleEntry).filter(
            ScheduleEntry.teacher_id == user.id,
            ScheduleEntry.is_cancelled.is_(False),
        )
        today_entries = (
            own.filter(ScheduleEntry.date == today)
            .order_by(ScheduleEntry.start_time)
            .all()
        )
        week_count = own.filter(
            ScheduleEntry.date >= week_start, ScheduleEntry.date <= week_end
        ).count()
        group_ids = [
            row[0]
            for row in own.with_entities(ScheduleEntry.group_id).distinct().all()
        ]
        students_total = (
            db.query(func.count(User.id))
            .filter(User.role == "student", User.group_id.in_(group_ids))
            .scalar()
            if group_ids
            else 0
        )
        totals = {"total": 0, "marked": 0, "attended": 0}
        for entry in today_entries:
            stats = attendance_stats(db, entry)
            for key in totals:
                totals[key] += stats[key]
        next_entry = (
            own.filter(
                or_(
                    ScheduleEntry.date > today,
                    (
                        (ScheduleEntry.date == today)
                        & (ScheduleEntry.start_time >= now.time())
                    ),
                )
            )
            .order_by(ScheduleEntry.date, ScheduleEntry.start_time)
            .first()
        )
        payload.update(
            {
                "role_stats": "teacher",
                "teacher": {
                    "lessons_today": len(today_entries),
                    "lessons_week": week_count,
                    "students_total": students_total or 0,
                    "today_attendance": totals,
                    "today_lessons": [
                        lesson_to_dict(db, entry, user) for entry in today_entries
                    ],
                    "next_lesson": lesson_to_dict(db, next_entry, user)
                    if next_entry
                    else None,
                },
            }
        )
        return payload

    payload.update({"role_stats": "admin"})
    return payload


@router.get("/achievements")
def get_achievements(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    achievements = (
        db.query(Achievement)
        .filter(Achievement.is_active.is_(True))
        .order_by(Achievement.threshold)
        .all()
    )
    earned_ids = {
        row[0]
        for row in db.query(UserAchievement.achievement_id)
        .filter(UserAchievement.user_id == user.id)
        .all()
    }
    return {
        "achievements": [
            {
                **achievement_to_dict(item),
                "earned": item.id in earned_ids,
            }
            for item in achievements
        ],
        "my": achievements_for_user(db, user.id),
    }


@router.patch("/me/display")
def set_display(
    payload: DisplayUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.achievement_id is not None:
        achievement = db.get(Achievement, payload.achievement_id)
        if not achievement:
            raise HTTPException(status_code=404, detail="Достижение не найдено")
        owned = (
            db.query(UserAchievement.id)
            .filter(
                UserAchievement.user_id == user.id,
                UserAchievement.achievement_id == achievement.id,
            )
            .first()
        )
        if not owned:
            raise HTTPException(
                status_code=400, detail="Достижение ещё не получено"
            )
        user.display_emoji = achievement.emoji
        user.display_color = payload.color or achievement.color
    else:
        user.display_emoji = None
        user.display_color = payload.color or None
    db.commit()
    return user_to_dict(user)


@router.get("/rewards")
def get_rewards(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return {"rewards": active_rewards(db)}
