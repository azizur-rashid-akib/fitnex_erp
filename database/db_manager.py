"""SQLAlchemy database adapter for SQLite and XAMPP MySQL."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from config.settings import Settings
from database.orm_models import Base


class DatabaseManager:
    """Singleton repository boundary managing engine and ORM sessions.

    Business logic must use this class instead of importing a vendor-specific
    SQLAlchemy engine or database API directly.
    """

    _instance: DatabaseManager | None = None

    def __new__(cls) -> DatabaseManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self.settings = Settings()
        self._engine = self._create_engine()
        self._session_factory = sessionmaker(bind=self._engine, expire_on_commit=False)
        self._initialized = True

    def _create_engine(self) -> Engine:
        """Build the configured SQLite or XAMPP MySQL SQLAlchemy engine."""
        if self.settings.DB_MODE == "mysql":
            mysql = self.settings.MYSQL_CONFIG
            database = str(mysql["database"])
            self._ensure_mysql_database(mysql)
            url = (
                f"mysql+mysqlconnector://{mysql['user']}:{mysql['password']}@"
                f"{mysql['host']}:{mysql['port']}/{database}"
            )
            return create_engine(url, pool_pre_ping=True)

        sqlite_path: Path = self.settings.sqlite_path
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(f"sqlite:///{sqlite_path.as_posix()}", connect_args={"check_same_thread": False})

    @staticmethod
    def _ensure_mysql_database(mysql: dict[str, object]) -> None:
        """Create the configured MySQL database when it is missing.

        This bootstrap operation intentionally uses only the mysql-connector
        package because SQLAlchemy has no vendor-neutral database creation API.
        """
        try:
            import mysql.connector

            connection = mysql.connector.connect(
                host=str(mysql["host"]),
                port=int(mysql["port"]),
                user=str(mysql["user"]),
                password=str(mysql["password"]),
            )
            cursor = connection.cursor()
            try:
                database = str(mysql["database"])
                if not database.isidentifier():
                    raise ValueError("MYSQL_CONFIG.database must be a valid identifier")
                cursor.execute("CREATE DATABASE IF NOT EXISTS " + database + " CHARACTER SET utf8mb4")
            finally:
                cursor.close()
                connection.close()
        except ImportError as exc:
            raise RuntimeError("mysql-connector-python is required in MySQL mode") from exc
        except mysql.connector.Error as exc:
            raise RuntimeError(f"Could not connect to XAMPP MySQL: {exc}") from exc

    @property
    def engine(self) -> Engine:
        """Return the configured SQLAlchemy engine."""
        return self._engine

    def init_db(self) -> None:
        """Create all known ORM tables and validate database connectivity."""
        try:
            Base.metadata.create_all(self._engine)
        except OperationalError as exc:
            raise RuntimeError("Fitnex database initialization failed") from exc

    @contextmanager
    def get_session(self) -> Iterator[Session]:
        """Yield a transaction-scoped SQLAlchemy ORM session."""
        session = self._session_factory()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        else:
            session.commit()
        finally:
            session.close()


__all__ = ["DatabaseManager"]
