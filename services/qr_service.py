"""Static member QR token generation and PNG rendering."""

from __future__ import annotations

import re
from pathlib import Path

import qrcode
from qrcode.constants import ERROR_CORRECT_H

from config.settings import Settings


class QRService:
    """Generate immutable FITNEX-XXXX static member QR tokens."""

    TOKEN_PATTERN = re.compile(r"^FITNEX-[A-Z0-9]{4}$")

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.output_dir = self.settings.ASSETS_DIR / "qr_codes"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_token(self, member_id: int) -> str:
        """Return a stable, unique static token derived from the member ID."""
        if member_id < 1:
            raise ValueError("Member id must be positive")
        suffix = f"{member_id:04d}"[-4:]
        token = f"FITNEX-{suffix}"
        if not self.TOKEN_PATTERN.fullmatch(token):
            raise ValueError("Unable to generate a valid Fitnex QR token")
        return token

    def generate(self, qr_token: str) -> Path:
        """Render only the static QR token as a high-contrast PNG."""
        token = qr_token.strip().upper()
        if not self.TOKEN_PATTERN.fullmatch(token):
            raise ValueError("QR token must match FITNEX-XXXX")

        qr = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_H,
            box_size=12,
            border=4,
        )
        qr.add_data(token)
        qr.make(fit=True)
        image = qr.make_image(fill_color="black", back_color="white")

        output_path = self.output_dir / f"{token}.png"
        image.save(output_path)
        return output_path


__all__ = ["QRService"]
