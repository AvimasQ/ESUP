"""Точка входа FastAPI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import (
    APP_NAME,
    APP_VERSION,
    CLIENT_DIR,
    SECRET_KEY,
    SEED_ON_STARTUP,
    SESSION_COOKIE,
    SESSION_MAX_AGE,
)
from .db import Base, SessionLocal, engine
from .models import User
from .routers import admin, attendance, auth, leaderboard, meta, reports, schedule
from .seed import seed_demo


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if SEED_ON_STARTUP:
        with SessionLocal() as db:
            if not db.query(User.id).first():
                try:
                    result = seed_demo(db)
                    print(f"[startup] Демо-данные: {result}")
                except Exception as exc:  # noqa: BLE001
                    db.rollback()
                    print(f"[startup] Не удалось создать демо-данные: {exc}")
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="MVP системы посещаемости и геймификации для вуза",
    lifespan=lifespan,
)

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    session_cookie=SESSION_COOKIE,
    max_age=SESSION_MAX_AGE,
    same_site="lax",
    https_only=False,
)


@app.middleware("http")
async def no_cache_static(request, call_next):
    """Во время разработки не кэшируем CSS/JS, чтобы правки были видны сразу."""
    response = await call_next(request)
    if request.url.path.startswith(("/css/", "/js/")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}


@app.get("/api/public/info")
def public_info():
    return {
        "app_name": APP_NAME,
        "today": date.today().isoformat(),
        "demo": True,
        "demo_accounts": [
            {
                "login": "student",
                "password": "student123",
                "role": "Студент",
                "note": "Иванов Иван, подгруппа А",
            },
            {
                "login": "starosta",
                "password": "starosta123",
                "role": "Староста",
                "note": "Петрова Анна, может отмечать пары",
            },
            {
                "login": "teacher",
                "password": "teacher123",
                "role": "Преподаватель",
                "note": "ведёт пары в демо-расписании",
            },
        ],
    }


@app.get("/api")
def api_root():
    return JSONResponse(
        {
            "app": APP_NAME,
            "docs": "/docs",
            "health": "/api/health",
        }
    )


app.include_router(auth.router, prefix="/api")
app.include_router(meta.router, prefix="/api")
app.include_router(schedule.router, prefix="/api")
app.include_router(attendance.router, prefix="/api")
app.include_router(leaderboard.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(admin.router, prefix="/api")

app.mount("/", StaticFiles(directory=str(CLIENT_DIR), html=True), name="client")
