"""Read-only audit-log query and append-only write service."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from database.db_manager import DatabaseManager
from database.orm_models import AuditLogORM


class AuditLogger:
    """Append audit entries and provide filtered, read-only queries.

    This class intentionally exposes no update or delete operations: audit
    records are immutable commercial and academic ledger records.
    """

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.__db_manager = db_manager or DatabaseManager()

    def log_action(
        self,
        actor_user_id: int,
        action_type: str,
        target_entity: str,
        details: str,
    ) -> AuditLogORM:
        """Append one immutable audit record and return the persisted object."""
        if actor_user_id < 1:
            raise ValueError("A valid actor staff id is required")
        if not action_type.strip() or not target_entity.strip() or not details.strip():
            raise ValueError("Action type, target entity, and details are required")

        with self.__db_manager.get_session() as session:
            entry = AuditLogORM(
                actor_user_id=actor_user_id,
                action_type=action_type.strip(),
                target_entity=target_entity.strip(),
                details=details.strip(),
                timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            session.add(entry)
            session.flush()
            session.refresh(entry)
            return entry

    def get_logs(
        self,
        staff_id: int | None = None,
        action_type: str | None = None,
        search_text: str | None = None,
    ) -> list[AuditLogORM]:
        """Return filtered audit entries in newest-first order; never mutate data."""
        with self.__db_manager.get_session() as session:
            statement = select(AuditLogORM).order_by(AuditLogORM.timestamp.desc(), AuditLogORM.id.desc())
            if staff_id is not None:
                statement = statement.where(AuditLogORM.actor_user_id == staff_id)
            if action_type:
                statement = statement.where(AuditLogORM.action_type == action_type.strip())
            if search_text:
                needle = f"%{search_text.strip()}%"
                from sqlalchemy import or_

                statement = statement.where(or_(
                    AuditLogORM.target_entity.like(needle),
                    AuditLogORM.details.like(needle),
                    AuditLogORM.action_type.like(needle),
                ))

            entries = list(session.scalars(statement).all())
            for entry in entries:
                session.expunge(entry)
            return entries


__all__ = ["AuditLogger"]
