"""Build script for the commercial Fitnex ERP Windows executable."""

from __future__ import annotations

import subprocess
import sys


def main() -> None:
    """Invoke PyInstaller using the checked-in Fitnex spec file."""
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "fitnex_erp.spec"]
    raise SystemExit(subprocess.call(command))


if __name__ == "__main__":
    main()
