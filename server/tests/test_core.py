from __future__ import annotations

from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

from server.app.config import SAMPLE_SCHEDULE
from server.app.db import SessionLocal
from server.app.models import ScheduleEntry, User
from server.app.services import schedule_import as schedule_import_module
from server.app.services.rating import compute_stats
from server.app.services.schedule_import import (
    ParsedLesson,
    ParsedSchedule,
    _detect_owner,
    _expand_date_spec,
    _parse_block,
    parse_pdf_schedule,
)
from server.tests.conftest import login


def test_pdf_parser_extracts_group_and_lessons():
    parsed = parse_pdf_schedule(SAMPLE_SCHEDULE, 2026)
    assert parsed.kind == "group"
    assert parsed.owner == "ИДБ-25-12"
    lessons = parsed.lessons
    assert len(lessons) >= 30
    assert sum(len(lesson.dates) for lesson in lessons) >= 180
    assert any(lesson.subject == "История России" for lesson in lessons)
    assert any(lesson.subgroup == "А" for lesson in lessons)
    assert any(lesson.subgroup == "Б" for lesson in lessons)
    # Дубликат объединённой ячейки не должен превращаться в две пары.
    physical = [
        lesson
        for lesson in lessons
        if lesson.day == "Вторник"
        and lesson.subject == "Прикладная физическая культура"
        and lesson.lesson_type == "Лекция"
    ]
    assert len(physical) == 1
    assert parsed.warnings


def test_teacher_cell_extracts_group_and_room():
    lesson, spec, error = _parse_block(
        [
            "Алгоритмы и структуры данных.",
            "ИДБ-25-12. Лабораторная. (А). 247.",
            "[19.11-17.12 ч.н.]",
        ]
    )
    assert error is None
    assert lesson is not None
    assert lesson.subject == "Алгоритмы и структуры данных"
    assert lesson.groups == ["ИДБ-25-12"]
    assert lesson.subgroup == "А"
    assert lesson.room == "247"
    assert spec == "19.11-17.12 ч.н."


def test_detect_schedule_owner():
    assert _detect_owner("ИДБ-25-12") == ("group", "ИДБ-25-12")
    kind, owner = _detect_owner("Евдокимов С.А.")
    assert kind == "teacher"
    assert owner.startswith("Евдокимов")
    kind, owner = _detect_owner("Расписание преподавателя Евдокимов С.А.")
    assert kind == "teacher"
    assert owner.startswith("Евдокимов")


def test_expand_date_spec_weekly_and_biweekly():
    weekly, _ = _expand_date_spec("14.09-30.11 к.н.", 0, 2026)
    assert len(weekly) == 12
    assert weekly[0] == date(2026, 9, 14)
    assert weekly[-1] == date(2026, 11, 30)

    biweekly, _ = _expand_date_spec("28.10-25.11 ч.н.", 2, 2026)
    assert biweekly == [
        date(2026, 10, 28),
        date(2026, 11, 11),
        date(2026, 11, 25),
    ]


def test_compute_stats_percentage_and_streak():
    student = SimpleNamespace(id=1)
    lessons = [
        SimpleNamespace(
            id=1,
            date=date(2026, 9, 1),
            start_time=time(9, 0),
            end_time=time(10, 0),
        ),
        SimpleNamespace(
            id=2,
            date=date(2026, 9, 2),
            start_time=time(9, 0),
            end_time=time(10, 0),
        ),
        SimpleNamespace(
            id=3,
            date=date(2026, 9, 3),
            start_time=time(9, 0),
            end_time=time(10, 0),
        ),
    ]
    att_map = {
        (1, 1): SimpleNamespace(status="present"),
        (2, 1): SimpleNamespace(status="absent"),
        (3, 1): SimpleNamespace(status="excused"),
    }
    stats = compute_stats(student, lessons, att_map)
    assert stats["attended"] == 1
    assert stats["total"] == 3
    assert stats["excused"] == 1
    assert stats["percentage"] == 50.0
    assert stats["current_streak"] == 0


def test_login_roles_and_admin_access(client):
    user = login(client, "student", "student123")
    assert user["role"] == "student"
    assert user["permissions"]["can_view_admin"] is False
    assert client.get("/api/admin/overview").status_code == 403

    admin = login(client, "admin", "54321")
    assert admin["permissions"]["can_view_admin"] is True
    assert client.get("/api/admin/overview").status_code == 200


def test_teacher_marks_editable_lesson_and_deadline_blocks_closed(client):
    login(client, "teacher", "teacher123")
    schedule = client.get(
        f"/api/schedule/day?date={date.today().isoformat()}"
    ).json()
    editable = schedule["lessons"][0]
    assert editable["can_edit"] is True
    assert editable["can_view_full"] is True

    detail = client.get(f"/api/lessons/{editable['id']}").json()
    student_id = detail["students"][0]["id"]
    starosta = next(item for item in detail["students"] if item["is_starosta"])
    assert detail["group_starosta"]["id"] == starosta["id"]

    response = client.put(
        f"/api/lessons/{editable['id']}/attendance",
        json={"items": [{"student_id": student_id, "status": "present"}]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["summary"]["present"] == 1

    response = client.put(
        f"/api/lessons/{editable['id']}/responsible",
        json={"student_id": starosta["id"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["responsible"]["id"] == starosta["id"]

    closed_day = (date.today() - timedelta(days=2)).isoformat()
    closed_schedule = client.get(
        f"/api/schedule/day?date={closed_day}"
    ).json()
    closed = closed_schedule["lessons"][0]
    assert closed["can_edit"] is False
    response = client.put(
        f"/api/lessons/{closed['id']}/attendance",
        json={"items": [{"student_id": student_id, "status": "present"}]},
    )
    assert response.status_code == 403

    # Назначенный староста получает доступ к журналу этой пары.
    login(client, "starosta", "student123")
    starosta_detail = client.get(
        f"/api/lessons/{editable['id']}"
    ).json()
    assert starosta_detail["can_view_full"] is True
    assert starosta_detail["can_edit"] is True


def test_student_schedule_and_leaderboard(client):
    login(client, "student", "student123")
    schedule = client.get(
        f"/api/schedule/day?date={date.today().isoformat()}"
    ).json()
    assert schedule["lessons"]
    lesson_id = schedule["lessons"][0]["id"]

    detail = client.get(f"/api/lessons/{lesson_id}").json()
    assert detail["can_view_full"] is False
    assert "students" not in detail

    rating = client.get("/api/leaderboard?scope=group&period=all").json()
    assert rating["total_students"] == 2
    assert any(row["is_me"] for row in rating["rows"])


def test_teacher_report_download(client):
    login(client, "teacher", "teacher123")
    response = client.get("/api/reports/attendance.xlsx")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument"
    )
    assert len(response.content) > 1000


def test_admin_can_have_only_one_starosta_per_group(client):
    login(client, "admin", "54321")
    users = client.get("/api/admin/users").json()["users"]
    student = next(item for item in users if item["login"] == "student")
    starosta = next(item for item in users if item["login"] == "starosta")
    assert student["is_starosta"] is False
    assert starosta["is_starosta"] is True

    response = client.patch(
        f"/api/admin/users/{student['id']}",
        json={"is_starosta": True},
    )
    assert response.status_code == 200, response.text
    assert response.json()["is_starosta"] is True

    users = client.get("/api/admin/users").json()["users"]
    assert len([item for item in users if item["is_starosta"]]) == 1
    groups = client.get("/api/admin/groups").json()["groups"]
    assert groups[0]["starosta"]["full_name"] == "Студентов Иван Иванович"


def test_admin_creates_and_deletes_users(client):
    login(client, "admin", "54321")
    group_id = client.get("/api/admin/groups").json()["groups"][0]["id"]
    payload = {
        "login": "new_student",
        "password": "newpass123",
        "role": "student",
        "full_name": "Новый Студент",
        "group_id": group_id,
        "subgroup": "А",
        "is_starosta": False,
        "is_active": True,
    }
    response = client.post("/api/admin/users", json=payload)
    assert response.status_code == 200, response.text
    created = response.json()
    assert created["login"] == "new_student"
    assert created["role"] == "student"

    login(client, "new_student", "newpass123")
    assert client.get("/api/auth/me").json()["login"] == "new_student"

    login(client, "admin", "54321")
    assert client.post("/api/admin/users", json=payload).status_code == 400

    tech_payload = {
        **payload,
        "login": "new_tech",
        "role": "tech",
        "password": "techpass123",
    }
    assert client.post("/api/admin/users", json=tech_payload).status_code == 400

    response = client.delete(f"/api/admin/users/{created['id']}")
    assert response.status_code == 200, response.text
    users = client.get("/api/admin/users").json()["users"]
    assert all(item["login"] != "new_student" for item in users)

    tech = next(item for item in users if item["login"] == "tech")
    assert client.delete(f"/api/admin/users/{tech['id']}").status_code == 403
    admin = next(item for item in users if item["login"] == "admin")
    assert client.delete(f"/api/admin/users/{admin['id']}").status_code == 400


def test_admin_creates_starosta_without_duplicates(client):
    login(client, "admin", "54321")
    group_id = client.get("/api/admin/groups").json()["groups"][0]["id"]
    payload = {
        "login": "new_starosta",
        "password": "newpass123",
        "role": "student",
        "full_name": "Новая Староста",
        "group_id": group_id,
        "subgroup": "А",
        "is_starosta": True,
        "is_active": True,
    }
    response = client.post("/api/admin/users", json=payload)
    assert response.status_code == 200, response.text
    users = client.get("/api/admin/users").json()["users"]
    starostas = [item for item in users if item["is_starosta"]]
    assert len(starostas) == 1
    assert starostas[0]["login"] == "new_starosta"


def test_admin_deletes_student_with_attendance(client):
    login(client, "teacher", "teacher123")
    schedule = client.get(
        f"/api/schedule/day?date={date.today().isoformat()}"
    ).json()
    lesson = schedule["lessons"][0]
    detail = client.get(f"/api/lessons/{lesson['id']}").json()
    student = detail["students"][0]
    response = client.put(
        f"/api/lessons/{lesson['id']}/attendance",
        json={"items": [{"student_id": student["id"], "status": "present"}]},
    )
    assert response.status_code == 200, response.text

    login(client, "admin", "54321")
    response = client.delete(f"/api/admin/users/{student['id']}")
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert any("посещаемости" in warning for warning in warnings)


def test_admin_deletes_teacher_and_keeps_lessons(client):
    login(client, "admin", "54321")
    users = client.get("/api/admin/users").json()["users"]
    teacher = next(item for item in users if item["login"] == "teacher")
    response = client.delete(f"/api/admin/users/{teacher['id']}")
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert any("пар без преподавателя" in warning for warning in warnings)

    schedule = client.get(
        f"/api/schedule/day?date={date.today().isoformat()}"
    ).json()
    assert schedule["lessons"]
    assert all(item["teacher_id"] is None for item in schedule["lessons"])


def test_import_teacher_schedule_creates_entries(client, monkeypatch):
    future = date.today() + timedelta(days=3)
    parsed = ParsedSchedule(
        kind="teacher",
        owner="Тестов П.П.",
        lessons=[
            ParsedLesson(
                day="Понедельник",
                pair=5,
                start="15:50",
                end="17:25",
                subject="Новый предмет",
                teacher=None,
                lesson_type="Семинар",
                room="202",
                subgroup=None,
                groups=["ТЕСТ-01"],
                dates=[future],
            )
        ],
        warnings=[],
    )
    monkeypatch.setattr(
        schedule_import_module,
        "parse_pdf_schedule",
        lambda *args, **kwargs: parsed,
    )

    with SessionLocal() as db:
        teacher = db.query(User).filter(User.login == "teacher").one()
        summary = schedule_import_module.import_schedule_pdf(
            db,
            "teacher.pdf",
            2026,
            actor=None,
            filename="teacher.pdf",
        )
        assert summary["kind"] == "teacher"
        assert summary["teacher"] == teacher.full_name
        assert summary["group"] is None
        assert summary["lessons_created"] == 1
        entry = (
            db.query(ScheduleEntry)
            .filter(
                ScheduleEntry.date == future,
                ScheduleEntry.pair_number == 5,
            )
            .one()
        )
        assert entry.teacher_id == teacher.id
        assert entry.group.name == "ТЕСТ-01"
        assert entry.discipline.name == "Новый предмет"
        assert entry.room == "202"


def test_teacher_import_skips_existing_group_lesson(client, monkeypatch):
    parsed = ParsedSchedule(
        kind="teacher",
        owner="Тестов П.П.",
        lessons=[
            ParsedLesson(
                day="Вторник",
                pair=1,
                start="00:00",
                end="00:01",
                subject="Тестовый предмет",
                teacher=None,
                lesson_type="Семинар",
                room="101",
                subgroup=None,
                groups=["ТЕСТ-01"],
                dates=[date.today()],
            )
        ],
        warnings=[],
    )
    monkeypatch.setattr(
        schedule_import_module,
        "parse_pdf_schedule",
        lambda *args, **kwargs: parsed,
    )

    with SessionLocal() as db:
        summary = schedule_import_module.import_schedule_pdf(
            db,
            "teacher.pdf",
            2026,
            actor=None,
            filename="teacher.pdf",
        )
        assert summary["lessons_created"] == 0
        assert summary["lessons_skipped"] == 1
        entries = (
            db.query(ScheduleEntry)
            .filter(
                ScheduleEntry.date == date.today(),
                ScheduleEntry.pair_number == 1,
            )
            .all()
        )
        assert len(entries) == 1


def test_teacher_comments_any_time_but_student_cannot(client):
    login(client, "teacher", "teacher123")
    closed_day = (date.today() - timedelta(days=2)).isoformat()
    lesson = client.get(f"/api/schedule/day?date={closed_day}").json()["lessons"][0]
    detail = client.get(f"/api/lessons/{lesson['id']}").json()
    assert detail["can_edit"] is False
    assert detail["can_comment"] is True

    response = client.post(
        f"/api/lessons/{lesson['id']}/comment",
        json={"comment": "Комментарий после пары"},
    )
    assert response.status_code == 200, response.text
    assert client.get(f"/api/lessons/{lesson['id']}").json()["comment"] == (
        "Комментарий после пары"
    )

    login(client, "student", "student123")
    response = client.post(
        f"/api/lessons/{lesson['id']}/comment",
        json={"comment": "Не должно сохраниться"},
    )
    assert response.status_code == 403


def test_teacher_reschedules_future_lesson_only(client):
    login(client, "teacher", "teacher123")
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    lesson = client.get(f"/api/schedule/day?date={tomorrow}").json()["lessons"][0]
    assert lesson["can_reschedule"] is True
    assert lesson["can_comment"] is True
    assert lesson["can_edit"] is False

    # Занимаем вторую пару другого дня и проверяем, что она недоступна.
    with SessionLocal() as db:
        db.add(
            ScheduleEntry(
                external_key="test-reschedule-conflict",
                date=date.today() + timedelta(days=1),
                pair_number=2,
                start_time=time(10, 15),
                end_time=time(11, 50),
                discipline_id=lesson["discipline_id"],
                teacher_id=lesson["teacher_id"],
                group_id=lesson["group_id"],
                room="102",
                lesson_type="Семинар",
            )
        )
        db.commit()

    options = client.get(
        f"/api/lessons/{lesson['id']}/reschedule-options"
    ).json()
    assert options["current"]["pair_number"] == lesson["pair_number"]
    occupied = next(item for item in options["options"] if item["pair_number"] == 2)
    assert occupied["available"] is False
    assert occupied["reason"]
    free = next(
        item
        for item in options["options"]
        if item["available"] and not item["current"]
    )

    response = client.put(
        f"/api/lessons/{lesson['id']}/reschedule",
        json={"pair_number": free["pair_number"]},
    )
    assert response.status_code == 200, response.text
    moved = response.json()["lesson"]
    assert moved["pair_number"] == free["pair_number"]
    assert moved["start_time"] == free["start_time"]

    # Сегодняшнюю пару переносить уже нельзя.
    today_lesson = client.get(
        f"/api/schedule/day?date={date.today().isoformat()}"
    ).json()["lessons"][0]
    assert today_lesson["can_reschedule"] is False
    assert (
        client.get(f"/api/lessons/{today_lesson['id']}/reschedule-options").status_code
        == 403
    )

    # Студент не может переносить пары.
    login(client, "student", "student123")
    response = client.put(
        f"/api/lessons/{lesson['id']}/reschedule",
        json={"pair_number": 1},
    )
    assert response.status_code == 403


def test_admin_and_tech_can_reschedule_future_lesson(client):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    login(client, "admin", "54321")
    lesson = client.get(f"/api/schedule/day?date={tomorrow}").json()["lessons"][0]
    assert lesson["can_reschedule"] is True
    options = client.get(
        f"/api/lessons/{lesson['id']}/reschedule-options"
    ).json()
    free = next(
        item
        for item in options["options"]
        if item["available"] and not item["current"]
    )
    response = client.put(
        f"/api/lessons/{lesson['id']}/reschedule",
        json={"pair_number": free["pair_number"]},
    )
    assert response.status_code == 200, response.text

    login(client, "tech", "54321")
    lesson = client.get(f"/api/schedule/day?date={tomorrow}").json()["lessons"][0]
    assert lesson["can_reschedule"] is True
    options = client.get(
        f"/api/lessons/{lesson['id']}/reschedule-options"
    ).json()
    free = next(
        item
        for item in options["options"]
        if item["available"] and not item["current"]
    )
    response = client.put(
        f"/api/lessons/{lesson['id']}/reschedule",
        json={"pair_number": free["pair_number"]},
    )
    assert response.status_code == 200, response.text
