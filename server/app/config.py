"""Конфигурация приложения.

Все значения можно переопределить переменными окружения.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = SERVER_DIR.parent
DATA_DIR = SERVER_DIR / "data"
CLIENT_DIR = PROJECT_DIR / "client"

DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "app.db")))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")

SECRET_KEY = os.getenv("SECRET_KEY", "attendance-mvp-dev-secret-change-me")
SESSION_COOKIE = "attendance_session"
SESSION_MAX_AGE = int(os.getenv("SESSION_MAX_AGE", str(14 * 24 * 3600)))

SEED_ON_STARTUP = os.getenv("SEED_ON_STARTUP", "1") == "1"
DEMO_YEAR = int(os.getenv("DEMO_YEAR", str(date.today().year)))

SAMPLE_SCHEDULE = DATA_DIR / "sample_schedule.pdf"
SAMPLE_STUDENTS = DATA_DIR / "demo_students.csv"

APP_NAME = "ЭСУП — электронная система учёта посещаемости"
APP_VERSION = "0.1.2"
