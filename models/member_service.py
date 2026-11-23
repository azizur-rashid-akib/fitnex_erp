"""Encapsulated member-domain mutations kept separate from SQLAlchemy models."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import select

from database.db_manager import DatabaseManager
from database.orm_models import FreezeLogORM, MemberORM, TransactionORM
from models.person import Manager
from services.audit_logger import AuditLogger


class MemberService:
    """Apply validated member due and freeze operations through the DB adapter."""

    def __init__(
        self,
        member_id: int,
        due_balance: Decimal | int | str = Decimal("0.00"),
        qr_token: str = "",
        db_manager: DatabaseManager | None = None,
    ) -> None:
        if member_id < 1:
            raise ValueError("Member id must be a positive integer")
        self.__member_id = member_id
        try:
            initial_due = Decimal(str(due_balance))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValueError("Due balance must be a valid number") from exc
        if not initial_due.is_finite():
            raise ValueError("Due balance must be finite")
        if initial_due < 0:
            raise ValueError("Due balance cannot be negative")
        self.__due_balance = initial_due.quantize(Decimal("0.01"))
        self.__qr_token = qr_token.strip()
        self.__db_manager = db_manager or DatabaseManager()
        self.__audit_logger = AuditLogger(self.__db_manager)

    @property
    def due_balance(self) -> Decimal:
        """Return the encapsulated due balance without exposing mutation."""
        return self.__due_balance

    @property
    def qr_token(self) -> str:
        """Return the member's static QR token."""
        return self.__qr_token

    @staticmethod
    def _as_money(amount: Decimal | int | str) -> Decimal:
        """Convert and validate a monetary amount."""
        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValueError("Amount must be a valid number") from exc
        if not value.is_finite():
            raise ValueError("Amount must be finite")
        if value <= 0:
            raise ValueError("Amount must be greater than zero")
        return value.quantize(Decimal("0.01"))

    def add_due(self, amount: Decimal | int | str, staff: object) -> Decimal:
        """Safely increase due balance and add an immutable POS_Due ledger entry."""
        value = self._as_money(amount)
        staff_id = getattr(staff, "id", None)
        if not isinstance(staff_id, int) or staff_id < 1:
            raise ValueError("A valid staff actor is required")

        with self.__db_manager.get_session() as session:
            member = session.get(MemberORM, self.__member_id)
            if member is None:
                raise LookupError("Member was not found")
            member.due_balance = Decimal(str(member.due_balance)) + value
            session.add(TransactionORM(
                member_id=member.id,
                staff_id=staff_id,
                supplement_id=None,
                tx_type="POS_Due",
                amount=value,
                payment_mode="Due",
                notes="Due balance added",
            ))
            self.__due_balance = Decimal(str(member.due_balance)).quantize(Decimal("0.01"))

        self.__audit_logger.log_action(
            staff_id,
            "DUE_UPDATED",
            f"Member:{self.__member_id}",
            f"Added due balance {value:.2f} BDT",
        )
        return self.__due_balance

    def pay_due(self, amount: Decimal | int | str, staff: object, payment_mode: str) -> Decimal:
        """Pay part or all of a due and record an immutable Due_Payment entry."""
        value = self._as_money(amount)
        if payment_mode not in {"Cash", "bKash", "Card"}:
            raise ValueError("Payment mode must be Cash, bKash, or Card")
        staff_id = getattr(staff, "id", None)
        if not isinstance(staff_id, int) or staff_id < 1:
            raise ValueError("A valid staff actor is required")

        with self.__db_manager.get_session() as session:
            member = session.get(MemberORM, self.__member_id)
            if member is None:
                raise LookupError("Member was not found")
            current = Decimal(str(member.due_balance))
            if value > current:
                raise ValueError("Payment amount cannot exceed the pending due")
            member.due_balance = (current - value).quantize(Decimal("0.01"))
            session.add(TransactionORM(
                member_id=member.id,
                staff_id=staff_id,
                supplement_id=None,
                tx_type="Due_Payment",
                amount=value,
                payment_mode=payment_mode,
                notes="Due balance payment",
            ))
            self.__due_balance = Decimal(str(member.due_balance)).quantize(Decimal("0.01"))

        self.__audit_logger.log_action(
            staff_id,
            "DUE_PAYMENT",
            f"Member:{self.__member_id}",
            f"Collected due payment {value:.2f} BDT via {payment_mode}",
        )
        return self.__due_balance

    def apply_membership_freeze(
        self,
        member_id: int,
        freeze_days: int,
        reason: str,
        manager: Manager,
        raw_pin: str,
    ) -> FreezeLogORM:
        """Apply a validated freeze and persist freeze/audit ledgers atomically."""
        if member_id != self.__member_id:
            raise ValueError("Member service and member id do not match")
        if not isinstance(freeze_days, int) or freeze_days < 10:
            raise ValueError("Freeze duration must be at least 10 days")
        if not reason or not reason.strip():
            raise ValueError("A valid freeze reason is required")
        if not isinstance(manager, Manager):
            raise ValueError("Only a Manager can approve a freeze")
        if not manager.verify_freeze_pin(raw_pin):
            raise PermissionError("Invalid Manager freeze PIN")

        with self.__db_manager.get_session() as session:
            member = session.get(MemberORM, member_id)
            if member is None:
                raise LookupError("Member was not found")
            if member.package_months < 3:
                raise ValueError("Membership freeze requires at least a 3-month package")

            old_expiry = member.expiry_date
            new_expiry = old_expiry + timedelta(days=freeze_days)
            member.status = "Frozen"
            member.expiry_date = new_expiry

            freeze_log = FreezeLogORM(
                member_id=member.id,
                approved_by_user_id=manager.id,
                reason=reason.strip(),
                freeze_days=freeze_days,
                freeze_start=date.today(),
                old_expiry_date=old_expiry,
                new_expiry_date=new_expiry,
            )
            session.add(freeze_log)
            session.flush()
            session.refresh(freeze_log)
            member_code = member.member_code

        self.__audit_logger.log_action(
            manager.id,
            "MEMBERSHIP_FREEZE",
            f"Member:{member_code}",
            f"Approved {freeze_days}-day freeze ({reason.strip()}); expiry extended to {new_expiry.isoformat()}",
        )
        return freeze_log

    def log_member_admission(self, staff: object, package_months: int, fee: Decimal | int | str) -> None:
        """Record immutable audit information for a member admission."""
        staff_id = getattr(staff, "id", None)
        if not isinstance(staff_id, int) or staff_id < 1:
            raise ValueError("A valid staff actor is required")
        self.__audit_logger.log_action(
            staff_id,
            "MEMBER_ADMISSION",
            f"Member:{self.__member_id}",
            f"Member admitted for {package_months} month(s); fee {Decimal(str(fee)):.2f} BDT",
        )

    def log_card_issue(self, staff: object) -> None:
        """Record immutable audit information for printing or issuing a member card."""
        staff_id = getattr(staff, "id", None)
        if not isinstance(staff_id, int) or staff_id < 1:
            raise ValueError("A valid staff actor is required")
        self.__audit_logger.log_action(
            staff_id,
            "MEMBER_CARD_ISSUE",
            f"Member:{self.__member_id}",
            f"Issued card with static QR token {self.__qr_token}",
        )

    @staticmethod
    def calculate_bmi(weight_kg: Decimal | int | float | str, height_cm: Decimal | int | float | str) -> Decimal:
        """Calculate BMI from kilograms and centimeters."""
        try:
            weight = Decimal(str(weight_kg))
            height = Decimal(str(height_cm))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValueError("Weight and height must be valid numbers") from exc
        if weight <= 0 or height <= 0:
            raise ValueError("Weight and height must be positive")

        meters = height / Decimal("100")
        return (weight / (meters * meters)).quantize(Decimal("0.01"))


__all__ = ["MemberService"]
