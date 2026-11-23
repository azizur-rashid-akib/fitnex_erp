"""Fitnex ERP role-domain hierarchy and role permissions."""

from __future__ import annotations

from abc import ABC, abstractmethod

import bcrypt


class Person(ABC):
    """Abstract person contract shared by staff and member roles."""

    def __init__(self, person_id: int, full_name: str, phone: str, role: str) -> None:
        if person_id < 1:
            raise ValueError("Person id must be a positive integer")
        if not full_name.strip():
            raise ValueError("Full name is required")

        self.id = person_id
        self.full_name = full_name.strip()
        self.phone = phone.strip()
        self.role = role

    @abstractmethod
    def get_dashboard_permissions(self) -> list[str]:
        """Return permissions assigned to this role."""
        raise NotImplementedError


class Owner(Person):
    """Owner role with commercial analytics and configuration access."""

    def __init__(self, person_id: int, full_name: str, phone: str = "") -> None:
        super().__init__(person_id, full_name, phone, "Owner")

    def get_dashboard_permissions(self) -> list[str]:
        return [
            "financial_analytics", "profit_graphs", "staff_management",
            "package_pricing", "white_label_settings", "audit_logs_read_only",
            "hybrid_backup", "mini_pos",
        ]


class Manager(Person):
    """Reception manager with freeze approval and no owner analytics."""

    def __init__(
        self,
        person_id: int,
        full_name: str,
        phone: str = "",
        secret_pin: str | None = None,
        secret_pin_hash: str | None = None,
    ) -> None:
        super().__init__(person_id, full_name, phone, "Manager")
        if secret_pin_hash:
            self.__secret_pin_hash = secret_pin_hash
        elif secret_pin:
            self.__secret_pin_hash = bcrypt.hashpw(secret_pin.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        else:
            self.__secret_pin_hash = None

    def verify_freeze_pin(self, raw_pin: str) -> bool:
        """Verify a Manager freeze PIN against its bcrypt hash."""
        if not raw_pin or self.__secret_pin_hash is None:
            return False
        try:
            return bcrypt.checkpw(raw_pin.encode("utf-8"), self.__secret_pin_hash.encode("utf-8"))
        except (ValueError, TypeError):
            return False

    def get_dashboard_permissions(self) -> list[str]:
        return [
            "member_onboarding", "card_printing", "qr_scanning",
            "freeze_requests", "defaulter_watchlist", "mini_pos",
        ]


class Trainer(Person):
    """Trainer role limited to assigned fitness and plan operations."""

    def __init__(self, person_id: int, full_name: str, phone: str = "") -> None:
        super().__init__(person_id, full_name, phone, "Trainer")

    def get_dashboard_permissions(self) -> list[str]:
        return [
            "assigned_members", "bmi_body_measurements",
            "workout_diet_templates", "fitness_history",
        ]


class Member(Person):
    """Member role restricted to the person's own portal data."""

    def __init__(
        self,
        person_id: int,
        full_name: str,
        phone: str,
        member_code: str,
        qr_token: str,
    ) -> None:
        super().__init__(person_id, full_name, phone, "Member")
        if not member_code.strip() or not qr_token.strip():
            raise ValueError("Member code and QR token are required")
        self.member_code = member_code.strip()
        self.qr_token = qr_token.strip()

    def get_dashboard_permissions(self) -> list[str]:
        return [
            "own_profile", "membership_status", "freeze_status",
            "pending_dues", "workout_diet_view", "weight_chart",
        ]


__all__ = ["Person", "Owner", "Manager", "Trainer", "Member"]
