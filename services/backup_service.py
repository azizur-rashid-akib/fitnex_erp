"""Offline-first local database snapshots and optional cloud-folder sync."""

from __future__ import annotations

import json
import shutil
import socket
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from config.settings import Settings
from database.db_manager import DatabaseManager


class BackupService:
    """Create timestamped SQLite/MySQL snapshots and pluggable folder sync."""

    def __init__(self, db_manager: DatabaseManager | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.db_manager = db_manager or DatabaseManager()
        self.backups_dir = self.settings.BACKUPS_DIR
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def is_online(self, timeout_seconds: float = 1.5) -> bool:
        """Check internet connectivity with a short DNS socket timeout."""
        try:
            with socket.create_connection(("1.1.1.1", 53), timeout=timeout_seconds):
                return True
        except OSError:
            return False

    @staticmethod
    def _json_default(value: object) -> str:
        """Serialize SQLAlchemy values that are not native JSON types."""
        if isinstance(value, Decimal):
            return str(value)
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)

    def create_snapshot(self) -> Path:
        """Create a timestamped snapshot and return its local Path."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        if self.settings.DB_MODE == "sqlite":
            source = self.settings.sqlite_path
            if not source.exists():
                raise FileNotFoundError(f"SQLite database not found: {source}")
            destination = self.backups_dir / f"fitnex_{timestamp}.db"
            shutil.copy2(source, destination)
            return destination

        destination = self.backups_dir / f"fitnex_mysql_{timestamp}.json"
        snapshot: dict[str, list[dict[str, object]]] = {}

        with self.db_manager.get_session() as session:
            from sqlalchemy import MetaData

            metadata = MetaData()
            metadata.reflect(bind=self.db_manager.engine)
            for table_name, table in metadata.tables.items():
                rows = session.execute(table.select()).mappings().all()
                snapshot[table_name] = [dict(row) for row in rows]

        destination.write_text(json.dumps(snapshot, default=self._json_default, indent=2, ensure_ascii=False), encoding="utf-8")
        return destination

    def sync_to_cloud_folder(self, target_dir: str | Path) -> dict[str, object]:
        """Copy all local snapshots into a OneDrive/Google Drive sync folder."""
        online = self.is_online()
        target = Path(target_dir)
        target.mkdir(parents=True, exist_ok=True)
        copied = 0

        for snapshot in sorted(self.backups_dir.glob("fitnex_*")):
            if snapshot.is_file():
                destination = target / snapshot.name
                shutil.copy2(snapshot, destination)
                copied += 1

        return {
            "status": "Online sync complete" if online else "Offline cloud-folder copy complete",
            "online": online,
            "target_dir": str(target),
            "copied_files": copied,
        }


__all__ = ["BackupService"]
