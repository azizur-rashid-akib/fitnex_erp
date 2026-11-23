"""HMAC-SHA256 machine-license validation for Fitnex ERP."""

from __future__ import annotations

import hashlib
import hmac
import os
import subprocess
import sys
import uuid
from pathlib import Path


class LicenseManager:
    """Bind an activation key to one Windows hardware fingerprint."""

    SECRET_SALT = os.getenv("FITNEX_LICENSE_SALT", "FITNEX-ERP-LOCAL-HARDWARE-SALT-V1")

    def __init__(self, key_path: str | Path | None = None) -> None:
        project_dir = Path(__file__).resolve().parent.parent
        self.__key_path = Path(key_path) if key_path is not None else project_dir / "config" / "license.key"

    def get_machine_id(self) -> str:
        """Return a stable Windows motherboard UUID or MAC-address fallback."""
        if sys.platform.startswith("win"):
            try:
                result = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystemProduct).UUID"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                machine_uuid = result.stdout.strip()
                if machine_uuid and machine_uuid.upper() not in {"", "FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF", "TO BE FILLED BY O.E.M."}:
                    return "MACHINE:" + machine_uuid.upper()
            except (OSError, subprocess.SubprocessError):
                pass

        mac = uuid.getnode()
        return f"MACHINE:{mac:012X}"

    def _expected_key(self, machine_id: str) -> str:
        """Derive a license key for the normalized machine ID."""
        payload = machine_id.strip().upper().encode("utf-8")
        secret = self.SECRET_SALT.encode("utf-8")
        digest = hmac.new(secret, payload, hashlib.sha256).hexdigest().upper()
        compact = digest[:32]
        return "-".join(compact[index:index + 8] for index in range(0, 32, 8))

    def is_licensed(self) -> bool:
        """Validate the local license key against this PC's hardware ID."""
        if not self.__key_path.exists():
            return False
        try:
            key = self.__key_path.read_text(encoding="utf-8").strip().upper()
        except OSError:
            return False
        expected = self._expected_key(self.get_machine_id())
        return hmac.compare_digest(key, expected)

    def activate_license(self, key_str: str) -> bool:
        """Persist a key only when it matches this PC; otherwise return False."""
        normalized = key_str.strip().upper()
        expected = self._expected_key(self.get_machine_id())
        if not hmac.compare_digest(normalized, expected):
            return False
        self.__key_path.parent.mkdir(parents=True, exist_ok=True)
        self.__key_path.write_text(normalized + "\n", encoding="utf-8")
        return True

    def generate_key_for(self, machine_id: str) -> str:
        """Generate a key for a supplied Machine ID (developer CLI support)."""
        if not machine_id.strip():
            raise ValueError("Machine ID is required")
        return self._expected_key(machine_id)


__all__ = ["LicenseManager"]
