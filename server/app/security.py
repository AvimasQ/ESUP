"""Пароли, сессии и вспомогательные функции авторизации."""

from __future__ import annotations

import hashlib
import re
import secrets

import bcrypt
from sqlalchemy.orm import Session

from .models import User

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def _prepare(password: str) -> bytes:
    # bcrypt ограничен 72 байтами, поэтому сначала получаем SHA-256.
    return hashlib.sha256(password.encode("utf-8")).hexdigest().encode("ascii")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prepare(password), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prepare(password), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def generate_password(length: int = 10) -> str:
    return secrets.token_urlsafe(length)[:length]


def transliterate(value: str) -> str:
    result = []
    for char in value.lower():
        if char in TRANSLIT:
            result.append(TRANSLIT[char])
        elif char.isalnum():
            result.append(char)
        else:
            result.append("_")
    slug = re.sub(r"_+", "_", "".join(result)).strip("_")
    return slug or "user"


def unique_login(db: Session, full_name: str, prefix: str = "") -> str:
    """Подбирает свободный логин на основе ФИО."""
    parts = [p for p in re.split(r"\s+", full_name.strip()) if p]
    surname = parts[0] if parts else "user"
    base = transliterate((prefix + "_" if prefix else "") + surname)
    login = base
    counter = 2
    while db.query(User.id).filter(User.login == login).first():
        login = f"{base}{counter}"
        counter += 1
    return login
