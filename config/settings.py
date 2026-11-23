"""Configuration loading and persistence for Fitnex ERP."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, ClassVar


class Settings:
    """Load and save Fitnex configuration using executable-safe Path objects.

    The project directory is sourced relative to the entry script during
    development and relative to ``sys.executable`` for PyInstaller bundles.
    The mutable JSON and SQLite database are therefore kept in a writable
    application directory rather than inside a bundled executable directory.
    """

    DB_MODE: str
    MYSQL_CONFIG: dict[str, Any]
    SQLITE_PATH: str
    BRANDING: dict[str, str]
    PORTAL_PORT: int
    PACKAGE_PRICES: dict[int, float]

    DEFAULTS: ClassVar[dict[str, Any]] = {
        "DB_MODE": "sqlite",
        "MYSQL_CONFIG": {
            "host": "localhost",
            "port": 3306,
            "user": "root",
            "password": "",
            "database": "fitnex_erp",
        },
        "SQLITE_PATH": "fitnex_local.db",
        "BRANDING": {
            "gym_name": "Fitnex Gym",
            "gym_address": "",
            "gym_phone": "",
            "logo_path": "",
        },
        "PORTAL_PORT": 8080,
        "PACKAGE_PRICES": {1: 29.99, 3: 79.99, 6: 139.99, 12: 239.99},
    }

    def __init__(self, config_path: Path | None = None) -> None:
        """Initialize settings and load the JSON configuration."""
        self.APP_DIR: Path = self.resolve_app_dir()
        self.CONFIG_DIR: Path = self.APP_DIR / "config"
        self.CONFIG_PATH: Path = config_path or (self.CONFIG_DIR / "app_config.json")
        self.ASSETS_DIR: Path = self.APP_DIR / "assets"
        self.BACKUPS_DIR: Path = self.APP_DIR / "backups"
        self.load()

    @staticmethod
    def resolve_app_dir() -> Path:
        """Return the writable application directory for source or bundled mode."""
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent
        return Path(__file__).resolve().parent.parent

    @staticmethod
    def resolve_runtime_path(path_value: str | Path) -> Path:
        """Resolve a relative runtime path against the application directory."""
        path = Path(path_value)
        if path.is_absolute():
            return path.resolve()
        return (Settings.resolve_app_dir() / path).resolve()

    def load(self) -> dict[str, Any]:
        """Load settings, merge defaults, and validate supported values."""
        data = deepcopy(self.DEFAULTS)

        if self.CONFIG_PATH.exists():
            try:
                with self.CONFIG_PATH.open("r", encoding="utf-8") as config_file:
                    loaded = json.load(config_file)
                if not isinstance(loaded, dict):
                    raise ValueError("Configuration root must be a JSON object")

                for key in ("MYSQL_CONFIG", "BRANDING", "PACKAGE_PRICES"):
                    if isinstance(loaded.get(key), dict):
                        data[key].update(loaded[key])
                for key in ("DB_MODE", "SQLITE_PATH", "PORTAL_PORT"):
                    if key in loaded:
                        data[key] = loaded[key]
            except (json.JSONDecodeError, OSError, ValueError) as exc:
                raise RuntimeError(f"Unable to load Fitnex configuration: {exc}") from exc

        db_mode = str(data["DB_MODE"]).strip().lower()
        if db_mode not in {"sqlite", "mysql"}:
            raise ValueError("DB_MODE must be either 'sqlite' or 'mysql'")

        try:
            portal_port = int(data["PORTAL_PORT"])
        except (TypeError, ValueError) as exc:
            raise ValueError("PORTAL_PORT must be a valid integer") from exc
        if not 1 <= portal_port <= 65535:
            raise ValueError("PORTAL_PORT must be between 1 and 65535")

        self.DB_MODE = db_mode
        self.MYSQL_CONFIG = dict(data["MYSQL_CONFIG"])
        self.SQLITE_PATH = str(data["SQLITE_PATH"])
        self.BRANDING = dict(data["BRANDING"])
        self.PORTAL_PORT = portal_port
        self.PACKAGE_PRICES = {int(months): float(price) for months, price in data["PACKAGE_PRICES"].items()}
        return self.as_dict()

    def save(self) -> None:
        """Persist the current settings to the JSON configuration file."""
        self.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with self.CONFIG_PATH.open("w", encoding="utf-8") as config_file:
            json.dump(self.as_dict(), config_file, indent=2, ensure_ascii=False)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable copy of all settings."""
        return {
            "DB_MODE": self.DB_MODE,
            "MYSQL_CONFIG": dict(self.MYSQL_CONFIG),
            "SQLITE_PATH": self.SQLITE_PATH,
            "BRANDING": dict(self.BRANDING),
            "PORTAL_PORT": self.PORTAL_PORT,
            "PACKAGE_PRICES": dict(self.PACKAGE_PRICES),
        }

    @property
    def sqlite_path(self) -> Path:
        """Return the resolved writable SQLite database path."""
        return self.resolve_runtime_path(self.SQLITE_PATH)
