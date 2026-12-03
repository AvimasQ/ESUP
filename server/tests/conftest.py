"""Подготовка тестовой БД и клиента FastAPI."""

from __future__ import annotations

import os
import tempfile
from datetime import date, time, timedelta
from pathlib import Path

TEST_DIR = Path(tempfile.mkdtemp(prefix="attendance-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DIR / 'test.db'}"
os.environ["SEED_ON_STARTUP"] = "0"
os.environ["SECRET_KEY"] = "test-secret"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from server.app.db import Base, SessionLocal, engine  # noqa: E402
from server.app.main import app  # noqa: E402
from server.app.models import (  # noqa: E402
    Attendance,
    Discipline,
    Group,
    ScheduleEntry,
    User,
)
from server.app.security import hash_password  # noqa: E402


def _seed(db):
    group = Group(name="ТЕСТ-01", course=1, stream="ТЕСТ")
    db.add(group)
    db.flush()

    teacher = User(
        login="teacher",
        password_hash=hash_password("teacher123"),
        role="teacher",
        full_name="Тестов Пётр Петрович",
    )
    student = User(
        login="student",
        password_hash=hash_password("student123"),
        role="student",
        full_name="Студентов Иван Иванович",
        group_id=group.id,
        subgroup="А",
    )
    starosta = User(
        login="starosta",
        password_hash=hash_password("student123"),
        role="student",
        full_name="Старостова Анна Сергеевна",
        group_id=group.id,
        subgroup="А",
        is_starosta=True,
    )
    admin = User(
        login="admin",
        password_hash=hash_password("54321"),
        role="admin",
        full_name="Админ Админович",
    )
    tech = User(
        login="tech",
        password_hash=hash_password("54321"),
        role="tech",
        full_name="Техническая поддержка",
    )
    db.add_all([teacher, student, starosta, admin, tech])
    db.flush()

    discipline = Discipline(name="Тестовый предмет", short_name="Тест")
    db.add(discipline)
    db.flush()

    today = date.today()
    editable = ScheduleEntry(
        external_key="test-editable",
        date=today,
        pair_number=1,
        start_time=time(0, 0),
        end_time=time(0, 1),
        discipline_id=discipline.id,
        teacher_id=teacher.id,
        group_id=group.id,
        room="101",
        lesson_type="Семинар",
    )
    closed = ScheduleEntry(
        external_key="test-closed",
        date=today - timedelta(days=2),
        pair_number=1,
        start_time=time(0, 0),
        end_time=time(0, 1),
        discipline_id=discipline.id,
        teacher_id=teacher.id,
        group_id=group.id,
        room="101",
        lesson_type="Семинар",
    )
    next_closed = ScheduleEntry(
        external_key="test-next-closed",
        date=today - timedelta(days=2),
        pair_number=2,
        start_time=time(0, 2),
        end_time=time(0, 3),
        discipline_id=discipline.id,
        teacher_id=teacher.id,
        group_id=group.id,
        room="101",
        lesson_type="Семинар",
    )
    tomorrow = ScheduleEntry(
        external_key="test-tomorrow",
        date=today + timedelta(days=1),
        pair_number=1,
        start_time=time(8, 30),
        end_time=time(10, 5),
        discipline_id=discipline.id,
        teacher_id=teacher.id,
        group_id=group.id,
        room="101",
        lesson_type="Лекция",
    )
    db.add_all([editable, closed, next_closed, tomorrow])
    db.flush()
    return {
        "group": group,
        "teacher": teacher,
        "student": student,
        "starosta": starosta,
        "admin": admin,
        "tech": tech,
        "discipline": discipline,
        "editable": editable,
        "closed": closed,
        "tomorrow": tomorrow,
    }


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        _seed(db)
        db.commit()
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, login_name: str, password: str):
    response = client.post(
        "/api/auth/login",
        json={"login": login_name, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()
