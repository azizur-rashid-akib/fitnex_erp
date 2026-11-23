"""SQLAlchemy ORM definitions for Fitnex ERP's normalized data model."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base shared by every Fitnex ORM model."""


class UserORM(Base):
    """Staff account and role owner for ERP operations."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    secret_pin_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    salary_or_commission: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc).replace(tzinfo=None))

    issued_members: Mapped[list[MemberORM]] = relationship(back_populates="issuer", foreign_keys="MemberORM.issued_by_user_id")
    assigned_members: Mapped[list[MemberORM]] = relationship(back_populates="trainer", foreign_keys="MemberORM.assigned_trainer_id")
    approved_freezes: Mapped[list[FreezeLogORM]] = relationship(back_populates="approver", foreign_keys="FreezeLogORM.approved_by_user_id")
    fitness_records: Mapped[list[FitnessRecordORM]] = relationship(back_populates="trainer", foreign_keys="FitnessRecordORM.trainer_id")
    transactions: Mapped[list[TransactionORM]] = relationship(back_populates="staff")
    audit_logs: Mapped[list[AuditLogORM]] = relationship(back_populates="actor")


class MemberORM(Base):
    """Gym member membership state and live QR token."""

    __tablename__ = "members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    qr_token: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    photo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    package_months: Mapped[int] = mapped_column(Integer, nullable=False)
    monthly_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    due_balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    member_pin_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    issued_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    assigned_trainer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc).replace(tzinfo=None))

    issuer: Mapped[UserORM] = relationship(back_populates="issued_members", foreign_keys=[issued_by_user_id])
    trainer: Mapped[UserORM | None] = relationship(back_populates="assigned_members", foreign_keys=[assigned_trainer_id])
    freeze_logs: Mapped[list[FreezeLogORM]] = relationship(back_populates="member")
    fitness_records: Mapped[list[FitnessRecordORM]] = relationship(back_populates="member")
    transactions: Mapped[list[TransactionORM]] = relationship(back_populates="member")


class FreezeLogORM(Base):
    """Approved membership freeze history."""

    __tablename__ = "freeze_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="RESTRICT"), nullable=False)
    approved_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reason: Mapped[str] = mapped_column(String(50), nullable=False)
    freeze_days: Mapped[int] = mapped_column(Integer, nullable=False)
    freeze_start: Mapped[date] = mapped_column(Date, nullable=False)
    old_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    new_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc).replace(tzinfo=None))

    member: Mapped[MemberORM] = relationship(back_populates="freeze_logs")
    approver: Mapped[UserORM] = relationship(back_populates="approved_freezes", foreign_keys=[approved_by_user_id])


class FitnessRecordORM(Base):
    """Trainer-created body metrics and fitness plans."""

    __tablename__ = "fitness_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), nullable=False)
    trainer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    height_cm: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    bmi: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    chest_in: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    waist_in: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    arms_in: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    workout_plan: Mapped[str] = mapped_column(Text, nullable=False, default="")
    diet_chart: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc).replace(tzinfo=None))

    member: Mapped[MemberORM] = relationship(back_populates="fitness_records")
    trainer: Mapped[UserORM] = relationship(back_populates="fitness_records", foreign_keys=[trainer_id])


class SupplementORM(Base):
    """Supplement inventory and low-stock threshold."""

    __tablename__ = "supplements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    item_name: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    stock_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    low_stock_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    transactions: Mapped[list[TransactionORM]] = relationship(back_populates="supplement")


class TransactionORM(Base):
    """Immutable append-only commercial ledger entry."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[int | None] = mapped_column(ForeignKey("members.id", ondelete="RESTRICT"), nullable=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    supplement_id: Mapped[int | None] = mapped_column(ForeignKey("supplements.id", ondelete="RESTRICT"), nullable=True)
    tx_type: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc).replace(tzinfo=None))

    member: Mapped[MemberORM | None] = relationship(back_populates="transactions")
    staff: Mapped[UserORM] = relationship(back_populates="transactions")
    supplement: Mapped[SupplementORM | None] = relationship(back_populates="transactions")


class AuditLogORM(Base):
    """Immutable append-only security and operator audit record."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    target_entity: Mapped[str] = mapped_column(String(160), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc).replace(tzinfo=None))

    actor: Mapped[UserORM] = relationship(back_populates="audit_logs")


__all__ = [
    "Base",
    "UserORM",
    "MemberORM",
    "FreezeLogORM",
    "FitnessRecordORM",
    "SupplementORM",
    "TransactionORM",
    "AuditLogORM",
]
