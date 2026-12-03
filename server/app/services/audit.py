"""Журнал действий."""

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import AuditLog, User


def log_audit(
    db: Session,
    actor: User | None,
    action: str,
    entity: str = "",
    entity_id: int | None = None,
    details: str = "",
) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            action=action,
            entity=entity,
            entity_id=entity_id,
            details=details[:5000],
        )
    )
