"""Демонстрационные данные.

Скрипт можно запускать отдельно:
    python -m app.seed --reset
"""

from __future__ import annotations

import argparse
import random
from datetime import date, datetime, time, timedelta

from sqlalchemy import or_
from sqlalchemy.orm import Session

from .config import DEMO_YEAR, SAMPLE_SCHEDULE
from .constants import DEFAULT_PASSWORDS, TIME_SLOTS
from .db import Base, SessionLocal, engine
from .models import (
    Achievement,
    Attendance,
    Discipline,
    Group,
    LessonResponsible,
    Reward,
    ScheduleEntry,
    User,
)
from .security import hash_password
from .services.attendance_rules import students_for_lesson
from .services.rating import recalculate_achievements
from .services.schedule_import import (
    _get_or_create_discipline,
    _get_or_create_group,
    import_schedule_pdf,
)

STUDENT_NAMES = [
    "Иванов Иван Иванович",
    "Петрова Анна Сергеевна",
    "Смирнов Алексей Дмитриевич",
    "Кузнецова Мария Андреевна",
    "Волков Дмитрий Сергеевич",
    "Соколова Екатерина Павловна",
    "Морозов Артём Викторович",
    "Лебедева Ольга Игоревна",
    "Новиков Максим Алексеевич",
    "Егорова Софья Денисовна",
    "Козлов Никита Михайлович",
    "Павлова Виктория Романовна",
    "Семёнов Егор Александрович",
    "Голубева Алина Сергеевна",
    "Виноградов Кирилл Олегович",
    "Богданова Дарья Владимировна",
    "Воробьёв Илья Андреевич",
    "Фёдорова Полина Максимовна",
    "Михайлов Роман Евгеньевич",
    "Белова Анастасия Юрьевна",
]

ACHIEVEMENTS = [
    {
        "code": "attendance_90",
        "title": "90% посещаемости",
        "description": "Посещено не менее 90% прошедших пар",
        "emoji": "🔥",
        "color": "#f97316",
        "metric": "attendance",
        "threshold": 90,
    },
    {
        "code": "attendance_100",
        "title": "100% посещаемости",
        "description": "Ни одного пропуска без уважительной причины",
        "emoji": "💯",
        "color": "#16a34a",
        "metric": "attendance",
        "threshold": 100,
    },
    {
        "code": "streak_5",
        "title": "Серия 5",
        "description": "Пять посещённых пар подряд",
        "emoji": "⚡",
        "color": "#2563eb",
        "metric": "streak",
        "threshold": 5,
    },
    {
        "code": "streak_10",
        "title": "Серия 10",
        "description": "Десять посещённых пар подряд",
        "emoji": "🏆",
        "color": "#a855f7",
        "metric": "streak",
        "threshold": 10,
    },
]

REWARDS = [
    {
        "title": "Бесплатный обед",
        "description": "Два обеда в столовой вуза на семестр",
        "condition": "Топ-1 по посещаемости в группе за месяц",
        "emoji": "🍽️",
    },
    {
        "title": "Мерч вуза",
        "description": "Футболка или худи с символикой университета",
        "condition": "Посещаемость 90% и выше за семестр",
        "emoji": "👕",
    },
    {
        "title": "Билет на конференцию",
        "description": "Пригласительный на студенческую конференцию",
        "condition": "Серия из 10 посещённых пар подряд",
        "emoji": "🎟️",
    },
]


def _create_user(
    db: Session,
    login: str,
    password: str,
    role: str,
    full_name: str,
    group_id: int | None = None,
    subgroup: str | None = None,
    is_starosta: bool = False,
) -> User:
    user = db.query(User).filter(User.login == login).first()
    if user:
        return user
    user = User(
        login=login,
        password_hash=hash_password(password),
        role=role,
        full_name=full_name,
        group_id=group_id,
        subgroup=subgroup,
        is_starosta=is_starosta,
    )
    db.add(user)
    db.flush()
    return user


def _seed_reference_data(db: Session) -> None:
    if db.query(Achievement).count() == 0:
        for item in ACHIEVEMENTS:
            db.add(Achievement(**item))
    if db.query(Reward).count() == 0:
        for item in REWARDS:
            db.add(Reward(**item))
    db.flush()


def _fallback_schedule(db: Session, year: int) -> Group:
    """Если PDF недоступен, создаём простую сетку на текущую неделю."""
    group = _get_or_create_group(db, "ИДБ-25-12", year)
    teacher = _create_user(
        db,
        "teacher",
        DEFAULT_PASSWORDS["teacher"],
        "teacher",
        "Демо Преподаватель",
    )
    subjects = [
        "Основы цифрового производства",
        "Алгоритмы и структуры данных",
        "Философия",
        "Иностранный язык",
    ]
    monday = date.today() - timedelta(days=date.today().weekday())
    for day_offset in range(6):
        current = monday + timedelta(days=day_offset)
        for pair_index, subject in enumerate(subjects):
            discipline = _get_or_create_discipline(db, subject)
            start = TIME_SLOTS[pair_index][1]
            end = TIME_SLOTS[pair_index][2]
            start_h, start_m = map(int, start.split(":"))
            end_h, end_m = map(int, end.split(":"))
            key = f"demo-{current.isoformat()}-{group.id}-{pair_index}"
            if db.query(ScheduleEntry.id).filter(
                ScheduleEntry.external_key == key
            ).first():
                continue
            db.add(
                ScheduleEntry(
                    external_key=key,
                    date=current,
                    pair_number=TIME_SLOTS[pair_index][0],
                    start_time=time(start_h, start_m),
                    end_time=time(end_h, end_m),
                    discipline_id=discipline.id,
                    teacher_id=teacher.id,
                    group_id=group.id,
                    room="303",
                    lesson_type="Семинар",
                    source="demo",
                )
            )
    db.commit()
    return group


def _choose_demo_teacher(db: Session, group: Group, today: date) -> User | None:
    teachers = db.query(User).filter(User.role == "teacher").all()
    if not teachers:
        return None
    best = None
    best_score = -1
    for teacher in teachers:
        today_lessons = (
            db.query(ScheduleEntry)
            .filter(
                ScheduleEntry.teacher_id == teacher.id,
                ScheduleEntry.date == today,
                ScheduleEntry.is_cancelled.is_(False),
            )
            .all()
        )
        accessible_today = [
            entry
            for entry in today_lessons
            if not entry.subgroup or entry.subgroup == "А"
        ]
        total = (
            db.query(ScheduleEntry)
            .filter(ScheduleEntry.teacher_id == teacher.id)
            .count()
        )
        score = len(accessible_today) * 1000 + len(today_lessons) * 100 + total
        if teacher.full_name.startswith("Евдокимов"):
            score += 50
        if score > best_score:
            best = teacher
            best_score = score
    return best


def _ensure_demo_lesson(
    db: Session, group: Group, teacher: User, today: date
) -> ScheduleEntry | None:
    existing = (
        db.query(ScheduleEntry)
        .filter(
            ScheduleEntry.teacher_id == teacher.id,
            ScheduleEntry.date == today,
            ScheduleEntry.is_cancelled.is_(False),
            or_(
                ScheduleEntry.subgroup.is_(None),
                ScheduleEntry.subgroup == "А",
            ),
        )
        .order_by(ScheduleEntry.start_time)
        .first()
    )
    if existing:
        return existing
    if not teacher or not group:
        return None
    discipline = _get_or_create_discipline(db, "Основы цифрового производства")
    for pair_number, start, end in TIME_SLOTS:
        start_h, start_m = map(int, start.split(":"))
        end_h, end_m = map(int, end.split(":"))
        start_time = time(start_h, start_m)
        busy = (
            db.query(ScheduleEntry.id)
            .filter(
                ScheduleEntry.group_id == group.id,
                ScheduleEntry.date == today,
                ScheduleEntry.start_time == start_time,
            )
            .first()
        )
        if busy:
            continue
        entry = ScheduleEntry(
            external_key=f"demo-today-{today.isoformat()}-{group.id}-{pair_number}",
            date=today,
            pair_number=pair_number,
            start_time=start_time,
            end_time=time(end_h, end_m),
            discipline_id=discipline.id,
            teacher_id=teacher.id,
            group_id=group.id,
            room="303",
            lesson_type="Семинар",
            comment="Демонстрационная пара для проверки отметки посещаемости",
            source="demo",
        )
        db.add(entry)
        db.flush()
        return entry
    return None


def _seed_students(db: Session, group: Group) -> dict[str, User]:
    students: dict[str, User] = {}
    for index, full_name in enumerate(STUDENT_NAMES):
        if index == 0:
            login, subgroup, starosta = "student", "А", False
        elif index == 1:
            login, subgroup, starosta = "starosta", "А", True
        else:
            login, subgroup, starosta = (
                f"student{index}",
                "А" if index % 2 == 0 else "Б",
                False,
            )
        password = (
            DEFAULT_PASSWORDS["starosta"]
            if starosta
            else DEFAULT_PASSWORDS["student"]
        )
        user = db.query(User).filter(User.login == login).first()
        if not user:
            user = User(
                login=login,
                password_hash=hash_password(password),
                role="student",
                full_name=full_name,
                group_id=group.id,
                subgroup=subgroup,
                is_starosta=starosta,
            )
            db.add(user)
            db.flush()
        students[login] = user
    return students


def _seed_attendance(
    db: Session,
    group: Group,
    students: dict[str, User],
    admin: User,
    now: datetime,
) -> int:
    created = 0
    entries = (
        db.query(ScheduleEntry)
        .filter(
            ScheduleEntry.group_id == group.id,
            ScheduleEntry.date <= now.date(),
            ScheduleEntry.is_cancelled.is_(False),
        )
        .order_by(ScheduleEntry.date, ScheduleEntry.start_time)
        .all()
    )
    demo_student = students.get("student")
    starosta = students.get("starosta")

    for entry in entries:
        finished = datetime.combine(entry.date, entry.end_time) <= now
        if not finished:
            continue
        existing = {
            row[0]
            for row in db.query(Attendance.student_id)
            .filter(Attendance.lesson_id == entry.id)
            .all()
        }
        for student in students_for_lesson(db, entry):
            if student.id in existing:
                continue
            if starosta and student.id == starosta.id:
                status = "present"
            elif demo_student and student.id == demo_student.id:
                status = (
                    "absent" if (entry.id + student.id) % 30 == 0 else "present"
                )
            else:
                rng = random.Random(42 + student.id * 13 + entry.id)
                value = rng.random()
                if value < 0.85:
                    status = "present"
                elif value < 0.92:
                    status = "late"
                elif value < 0.97:
                    status = "absent"
                else:
                    status = "excused"
            marked_at = now if entry.date == now.date() else datetime.combine(
                entry.date, entry.end_time
            )
            db.add(
                Attendance(
                    lesson_id=entry.id,
                    student_id=student.id,
                    status=status,
                    marked_by_id=entry.teacher_id or admin.id,
                    marked_at=marked_at,
                    updated_at=marked_at,
                )
            )
            created += 1
    db.flush()
    return created


def _seed_responsible(
    db: Session, entry: ScheduleEntry | None, starosta: User | None
) -> None:
    if not entry or not starosta:
        return
    exists = (
        db.query(LessonResponsible.id)
        .filter(
            LessonResponsible.lesson_id == entry.id,
            LessonResponsible.student_id == starosta.id,
        )
        .first()
    )
    if not exists:
        db.add(
            LessonResponsible(
                lesson_id=entry.id,
                student_id=starosta.id,
            )
        )


def seed_demo(db: Session, reset: bool = False) -> dict:
    if reset:
        Base.metadata.drop_all(bind=db.get_bind())
        Base.metadata.create_all(bind=db.get_bind())
        db.expunge_all()
    elif db.query(User.id).first():
        return {"status": "skipped", "reason": "База уже содержит пользователей"}

    _seed_reference_data(db)
    admin = _create_user(
        db,
        "admin",
        DEFAULT_PASSWORDS["admin"],
        "admin",
        "Администрация вуза",
    )
    tech = _create_user(
        db,
        "tech",
        DEFAULT_PASSWORDS["tech"],
        "tech",
        "Техническая поддержка",
    )

    year = DEMO_YEAR
    group = None
    import_summary = None
    if SAMPLE_SCHEDULE.exists():
        try:
            import_summary = import_schedule_pdf(
                db, SAMPLE_SCHEDULE, year, actor=tech, filename=SAMPLE_SCHEDULE.name
            )
            group = db.query(Group).order_by(Group.id).first()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            print(f"[seed] Не удалось импортировать PDF: {exc}")
    if group is None:
        group = _fallback_schedule(db, year)

    students = _seed_students(db, group)

    today = date.today()
    demo_teacher = _choose_demo_teacher(db, group, today)
    if demo_teacher is None:
        demo_teacher = _create_user(
            db,
            "teacher",
            DEFAULT_PASSWORDS["teacher"],
            "teacher",
            "Демо Преподаватель",
        )
    else:
        existing = db.query(User).filter(User.login == "teacher").first()
        if not existing or existing.id == demo_teacher.id:
            demo_teacher.login = "teacher"
        demo_teacher.password_hash = hash_password(DEFAULT_PASSWORDS["teacher"])
        demo_teacher.is_active = True

    demo_entry = _ensure_demo_lesson(db, group, demo_teacher, today)
    db.commit()

    # Дежурный (староста) для демонстрационной пары.
    _seed_responsible(db, demo_entry, students.get("starosta"))

    now = datetime.now()
    attendance_created = _seed_attendance(
        db, group, students, admin, now
    )
    db.flush()
    achievements_added = recalculate_achievements(db)

    # Красивое отображение у демо-студентов.
    starosta = students.get("starosta")
    student = students.get("student")
    if starosta and not starosta.display_emoji:
        starosta.display_emoji = "💯"
        starosta.display_color = "#16a34a"
    if student and not student.display_emoji:
        student.display_emoji = "🔥"
        student.display_color = "#f97316"

    db.commit()

    return {
        "status": "ok",
        "group": group.name,
        "students": len(students),
        "attendance_created": attendance_created,
        "achievements_added": achievements_added,
        "import": import_summary,
        "demo_teacher": demo_teacher.full_name if demo_teacher else None,
        "demo_entry": demo_entry.id if demo_entry else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Демо-данные приложения")
    parser.add_argument(
        "--reset", action="store_true", help="Удалить текущую БД и создать заново"
    )
    args = parser.parse_args()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        result = seed_demo(db, reset=args.reset)
        print(result)


if __name__ == "__main__":
    main()
