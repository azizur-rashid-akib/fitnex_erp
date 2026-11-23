"""Zero-cost WhatsApp reminder bridge for Fitnex ERP."""

from __future__ import annotations

import re
import webbrowser
from datetime import date
from decimal import Decimal
from urllib.parse import quote


class WhatsAppBridge:
    """Normalize Bangladeshi numbers and open bilingual reminder URLs."""

    @staticmethod
    def normalize_phone(phone: str) -> str:
        """Convert common Bangladesh formats to 880XXXXXXXXXX."""
        digits = re.sub(r"[^0-9]", "", phone or "")
        if digits.startswith("880"):
            normalized = digits
        elif digits.startswith("0"):
            normalized = "880" + digits[1:]
        else:
            normalized = "880" + digits
        if len(normalized) < 12:
            raise ValueError("Invalid Bangladeshi phone number")
        return normalized

    @staticmethod
    def due_reminder(member_name: str, gym_name: str, due_amount: Decimal | int | float | str) -> str:
        """Build a bilingual Bangla/English due reminder."""
        amount = Decimal(str(due_amount)).quantize(Decimal("0.01"))
        return (
            f"Assalamu Alaikum {member_name}! / প্রিয় {member_name},\n"
            f"{gym_name} gym-এর pending due balance is BDT {amount:.2f}.\n"
            "Please clear your due at the front desk. / অনুগ্রহ করে ডু পাওনা পরিশোধ করুন।"
        )

    @staticmethod
    def expiry_reminder(member_name: str, gym_name: str, expiry_date: date | str) -> str:
        """Build a bilingual Bangla/English expiry reminder."""
        expiry = expiry_date.isoformat() if isinstance(expiry_date, date) else str(expiry_date)
        return (
            f"Assalamu Alaikum {member_name}! / প্রিয় {member_name},\n"
            f"Your {gym_name} membership expires on {expiry}.\n"
            "Please renew at the front desk. / অনুগ্রহ করে মেয়াদ নবায়ন করুন।"
        )

    def open_chat(self, phone: str, message: str) -> str:
        """Open the WhatsApp web/app chat URL and return it for status feedback."""
        normalized = self.normalize_phone(phone)
        url = f"https://wa.me/{normalized}?text={quote(message)}"
        webbrowser.open(url)
        return url


__all__ = ["WhatsAppBridge"]
