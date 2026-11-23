"""Focused OOP and freeze-rule tests for Fitnex ERP."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import bcrypt
import pytest
from sqlalchemy import select

from database.db_manager import DatabaseManager
from database.orm_models import MemberORM
from models.member_service import MemberService
from models.person import Manager, Member, Owner, Person, Trainer


@pytest.fixture(scope="module")
def db() -> DatabaseManager:
    from database.seed_data import seed_data

    seed_data()
    return DatabaseManager()


@pytest.fixture(scope="module")
def manager(db: DatabaseManager) -> Manager:
    from database.orm_models import UserORM

    with db.get_session() as session:
        orm_manager = session.scalar(select(UserORM).where(UserORM.username == "manager"))
        assert orm_manager is not None
        manager_id = orm_manager.id
        pin_hash = orm_manager.secret_pin_hash

    assert pin_hash is not None
    return Manager(manager_id, "Farhana Islam", "01700000000", secret_pin_hash=pin_hash)


def test_role_inheritance_and_distinct_permissions() -> None:
    owner = Owner(1, "Owner")
    manager = Manager(2, "Manager", secret_pin="4321")
    trainer = Trainer(3, "Trainer")
    member = Member(4, "Member", "01700000004", "FIT-1001", "FITNEX-1001")

    for person in (owner, manager, trainer, member):
        assert isinstance(person, Person)

    assert isinstance(owner, Owner)
    assert isinstance(manager, Manager)
    assert isinstance(trainer, Trainer)
    assert isinstance(member, Member)

    owner_permissions = set(owner.get_dashboard_permissions())
    manager_permissions = set(manager.get_dashboard_permissions())
    assert "financial_analytics" in owner_permissions
    assert "profit_graphs" not in manager_permissions
    assert "delete_permissions" not in manager_permissions
    assert "assigned_members" in trainer.get_dashboard_permissions()
    assert "own_profile" in member.get_dashboard_permissions()


def test_freeze_rejects_one_month_package(db: DatabaseManager, manager: Manager) -> None:
    from database.orm_models import UserORM

    with db.get_session() as session:
        owner = session.scalar(select(UserORM).where(UserORM.username == "owner"))
        trainer = session.scalar(select(UserORM).where(UserORM.username == "trainer"))
        assert owner is not None and trainer is not None
        member = session.scalar(select(MemberORM).where(MemberORM.member_code == "FIT-OOP-1M"))
        if member is None:
            member = MemberORM(
                member_code="FIT-OOP-1M",
                qr_token="FITNEX-OOP-1M",
                full_name="OOP One Month",
                phone="01700000101",
                package_months=1,
                monthly_fee=Decimal("2200.00"),
                start_date=date.today(),
                expiry_date=date.today() + timedelta(days=30),
                status="Active",
                due_balance=Decimal("0.00"),
                member_pin_hash=bcrypt.hashpw(b"1111", bcrypt.gensalt()).decode("utf-8"),
                issued_by_user_id=owner.id,
                assigned_trainer_id=trainer.id,
            )
            session.add(member)
            session.flush()
        member_id = member.id

    service = MemberService(member_id, qr_token="FITNEX-OOP-1M", db_manager=db)
    with pytest.raises(ValueError, match="3-month"):
        service.apply_membership_freeze(member_id, 12, "Travel", manager, "4321")


def test_freeze_rejects_five_days(db: DatabaseManager, manager: Manager) -> None:
    member = db.engine
    with db.get_session() as session:
        orm_member = session.scalar(select(MemberORM).where(MemberORM.member_code == "FIT-1006"))
        assert orm_member is not None
        member_id = orm_member.id

    service = MemberService(member_id, qr_token="FITNEX-1006", db_manager=db)
    with pytest.raises(ValueError, match="10 days"):
        service.apply_membership_freeze(member_id, 5, "Exam", manager, "4321")


def test_freeze_rejects_wrong_manager_pin(db: DatabaseManager, manager: Manager) -> None:
    with db.get_session() as session:
        orm_member = session.scalar(select(MemberORM).where(MemberORM.member_code == "FIT-1002"))
        assert orm_member is not None
        member_id = orm_member.id

    service = MemberService(member_id, qr_token="FITNEX-1002", db_manager=db)
    with pytest.raises(PermissionError, match="Invalid Manager"):
        service.apply_membership_freeze(member_id, 12, "Illness", manager, "9999")


def test_successful_freeze_extends_expiry_exactly_12_days(db: DatabaseManager, manager: Manager) -> None:
    with db.get_session() as session:
        orm_member = session.scalar(select(MemberORM).where(MemberORM.member_code == "FIT-1001"))
        assert orm_member is not None
        member_id = orm_member.id
        old_expiry = orm_member.expiry_date

    service = MemberService(member_id, qr_token="FITNEX-1001", db_manager=db)
    freeze_log = service.apply_membership_freeze(member_id, 12, "Travel", manager, "4321")

    with db.get_session() as session:
        orm_member = session.get(MemberORM, member_id)
        assert orm_member is not None
        assert orm_member.status == "Frozen"
        assert orm_member.expiry_date == old_expiry + timedelta(days=12)
        assert freeze_log.new_expiry_date == old_expiry + timedelta(days=12)


def test_negative_due_is_rejected(db: DatabaseManager, manager: Manager) -> None:
    with db.get_session() as session:
        orm_member = session.scalar(select(MemberORM).where(MemberORM.member_code == "FIT-1001"))
        assert orm_member is not None
        member_id = orm_member.id

    service = MemberService(member_id, qr_token="FITNEX-1001", db_manager=db)
    with pytest.raises(ValueError, match="greater than zero"):
        service.add_due(Decimal("-500.00"), manager)


def test_bmi_calculation() -> None:
    bmi = MemberService.calculate_bmi(Decimal("75.00"), Decimal("175.00"))
    assert bmi == Decimal("24.49")
