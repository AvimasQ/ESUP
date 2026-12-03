"""Авторизация."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import LoginRequest
from ..security import verify_password
from ..serializers import user_to_dict

router = APIRouter(prefix="/auth", tags=["auth"])


def _payload(user: User) -> dict:
    data = user_to_dict(user)
    data["permissions"] = {
        "can_manage_users": user.role in {"admin", "tech"},
        "can_view_reports": user.role in {"teacher", "admin", "tech"},
        "can_view_admin": user.role in {"admin", "tech"},
        "can_recalculate": user.role in {"admin", "tech"},
    }
    return data


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.login == payload.login.strip()).first()
    if not user or not user.is_active or not verify_password(
        payload.password, user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
        )
    request.session["user_id"] = user.id
    return _payload(user)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _payload(user)
