"""Pydantic-схемы запросов."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    login: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


class AttendanceItem(BaseModel):
    student_id: int
    status: str
    comment: str | None = None


class AttendanceSave(BaseModel):
    items: list[AttendanceItem]


class CommentRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


class ResponsibleRequest(BaseModel):
    student_id: int | None = None


class RescheduleRequest(BaseModel):
    pair_number: int = Field(ge=1, le=8)


class DisplayUpdate(BaseModel):
    achievement_id: int | None = None
    color: str | None = Field(default=None, max_length=16)


class AdminUserUpdate(BaseModel):
    role: str | None = None
    group_id: int | None = None
    subgroup: str | None = None
    is_starosta: bool | None = None
    is_active: bool | None = None


class AdminUserCreate(BaseModel):
    login: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=6, max_length=200)
    role: str
    full_name: str = Field(min_length=1, max_length=160)
    group_id: int | None = None
    subgroup: str | None = None
    is_starosta: bool = False
    is_active: bool = True
