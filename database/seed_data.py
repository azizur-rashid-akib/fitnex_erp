"""Idempotent demo seeding for Fitnex ERP."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import bcrypt
from sqlalchemy import select

from database.db_manager import DatabaseManager
from database.orm_models import (
    AuditLogORM,
    FitnessRecordORM,
    FreezeLogORM,
    MemberORM,
    SupplementORM,
    TransactionORM,
    UserORM,
)


def bcrypt_hash(value: str) -> str:
    """Hash a password or PIN for safe seed storage."""
    return bcrypt.hashpw(value.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def calculate_bmi(weight_kg: Decimal, height_cm: Decimal) -> Decimal:
    """Calculate BMI and return it with two decimal places."""
    meters = float(height_cm) / 100.0
    bmi = float(weight_kg) / (meters * meters)
    return Decimal(str(round(bmi, 2)))


def seed_data() -> None:
    """Populate demo users, members, plans, inventory, and ledgers once."""
    manager = DatabaseManager()
    manager.init_db()

    with manager.get_session() as session:
        owner = session.scalar(select(UserORM).where(UserORM.username == "owner"))
        if owner is None:
            owner = UserORM(full_name="Fitnex Owner", username="owner", password_hash=bcrypt_hash("admin123"), role="Owner", secret_pin_hash=None, salary_or_commission=Decimal("60000.00"), is_active=True)
            session.add(owner)
            session.flush()

        reception = session.scalar(select(UserORM).where(UserORM.username == "manager"))
        if reception is None:
            reception = UserORM(full_name="Farhana Islam", username="manager", password_hash=bcrypt_hash("mgr123"), role="Manager", secret_pin_hash=bcrypt_hash("4321"), salary_or_commission=Decimal("28000.00"), is_active=True)
            session.add(reception)
            session.flush()

        trainer = session.scalar(select(UserORM).where(UserORM.username == "trainer"))
        if trainer is None:
            trainer = UserORM(full_name="Arif Rahman", username="trainer", password_hash=bcrypt_hash("trn123"), role="Trainer", secret_pin_hash=None, salary_or_commission=Decimal("15000.00"), is_active=True)
            session.add(trainer)
            session.flush()

        today = date.today()
        members = [
            ("FIT-1001", "FITNEX-1001", "Tanvir Ahmed", "01711001001", 6, Decimal("2500.00"), today - timedelta(days=110), today + timedelta(days=70), "Active", Decimal("0.00"), "1234"),
            ("FIT-1002", "FITNEX-1002", "Nusrat Jahan", "01812002002", 3, Decimal("2200.00"), today - timedelta(days=70), today + timedelta(days=20), "Active", Decimal("0.00"), "2345"),
            ("FIT-1003", "FITNEX-1003", "Rakib Hasan", "01913003003", 12, Decimal("2800.00"), today - timedelta(days=300), today - timedelta(days=35), "Expired", Decimal("2800.00"), "3456"),
            ("FIT-1004", "FITNEX-1004", "Sadia Akter", "01614004004", 6, Decimal("2500.00"), today - timedelta(days=220), today - timedelta(days=40), "Expired", Decimal("1500.00"), "4567"),
            ("FIT-1005", "FITNEX-1005", "Mehedi Hasan", "01515005005", 3, Decimal("2200.00"), today - timedelta(days=20), today + timedelta(days=70), "Active", Decimal("2200.00"), "5678"),
            ("FIT-1006", "FITNEX-1006", "Tasnim Rahman", "01316006006", 6, Decimal("2500.00"), today - timedelta(days=90), today + timedelta(days=115), "Frozen", Decimal("0.00"), "6789"),
        ]

        demo_members: list[MemberORM] = []
        for code, token, name, phone, months, fee, start, expiry, status, due, pin in members:
            member = session.scalar(select(MemberORM).where(MemberORM.member_code == code))
            if member is None:
                member = MemberORM(
                    member_code=code,
                    qr_token=token,
                    full_name=name,
                    phone=phone,
                    photo_path=None,
                    package_months=months,
                    monthly_fee=fee,
                    start_date=start,
                    expiry_date=expiry,
                    status=status,
                    due_balance=due,
                    member_pin_hash=bcrypt_hash(pin),
                    issued_by_user_id=reception.id,
                    assigned_trainer_id=trainer.id,
                )
                session.add(member)
                session.flush()
            demo_members.append(member)

        supplements = [
            ("Whey Scoop", "Protein", Decimal("4200.00"), 18, 5),
            ("Pre-Workout Shot", "Pre-Workout", Decimal("150.00"), 3, 8),
            ("Mineral Water", "Drinks", Decimal("25.00"), 40, 10),
            ("Lifting Straps", "Accessories", Decimal("650.00"), 2, 5),
            ("Gym Gloves", "Accessories", Decimal("850.00"), 12, 4),
            ("BCAA Drink", "Recovery", Decimal("180.00"), 25, 6),
        ]
        for item_name, category, price, stock, threshold in supplements:
            supplement = session.scalar(select(SupplementORM).where(SupplementORM.item_name == item_name))
            if supplement is None:
                session.add(SupplementORM(item_name=item_name, category=category, unit_price=price, stock_qty=stock, low_stock_threshold=threshold))

        if not session.scalar(select(FitnessRecordORM).where(FitnessRecordORM.member_id == demo_members[0].id)):
            plans = [
                (demo_members[0], Decimal("78.50"), Decimal("172.00"), Decimal("39.50"), Decimal("82.00"), Decimal("13.00"), "PPL - Push, Pull, Legs\nRice-light lunch, dal, chicken breast, eggs"),
                (demo_members[1], Decimal("63.20"), Decimal("160.00"), Decimal("35.20"), Decimal("76.00"), Decimal("11.50"), "Fat Loss - 3 day full body\nRui fish, vegetables, oats, banana"),
                (demo_members[2], Decimal("82.10"), Decimal("175.00"), Decimal("40.00"), Decimal("88.00"), Decimal("14.00"), "Lean Bulk - PPL split\nDal, rice, chicken, tilapia, eggs"),
                (demo_members[3], Decimal("58.40"), Decimal("158.00"), Decimal("34.50"), Decimal("72.00"), Decimal("10.50"), "Fat Loss - Beginner 3 day\nChira, banana, chicken, dal, vegetables"),
                (demo_members[4], Decimal("74.20"), Decimal("168.00"), Decimal("38.00"), Decimal("80.50"), Decimal("12.80"), "PPL - Strength and conditioning\nRice, egg, pangas fish, oats"),
                (demo_members[5], Decimal("69.00"), Decimal("165.00"), Decimal("36.50"), Decimal("78.00"), Decimal("12.00"), "Lean Bulk - Upper/Lower\nChicken, dal, rice, banana, eggs"),
            ]
            for index, (member, weight, height, chest, waist, arms, plan_text) in enumerate(plans):
                session.add(FitnessRecordORM(
                    member_id=member.id,
                    trainer_id=trainer.id,
                    weight_kg=weight,
                    height_cm=height,
                    bmi=calculate_bmi(weight, height),
                    chest_in=chest,
                    waist_in=waist,
                    arms_in=arms,
                    workout_plan=plan_text,
                    diet_chart="Breakfast: chira/oats and banana\nLunch: rice, dal, vegetables and fish/chicken\nDinner: roti, eggs or lean protein",
                    recorded_at=datetime.now(timezone.utc) - timedelta(days=index * 7),
                ))

        frozen_member = demo_members[5]
        if not session.scalar(select(FreezeLogORM).where(FreezeLogORM.member_id == frozen_member.id)):
            freeze_start = today - timedelta(days=15)
            old_expiry = frozen_member.expiry_date - timedelta(days=10)
            session.add(FreezeLogORM(
                member_id=frozen_member.id,
                approved_by_user_id=reception.id,
                reason="Exam",
                freeze_days=10,
                freeze_start=freeze_start,
                old_expiry_date=old_expiry,
                new_expiry_date=frozen_member.expiry_date,
            ))

        existing_admission = session.scalar(select(TransactionORM).where(TransactionORM.member_id == demo_members[0].id).where(TransactionORM.tx_type == "Admission"))
        if existing_admission is None:
            session.add(TransactionORM(member_id=demo_members[0].id, staff_id=reception.id, supplement_id=None, tx_type="Admission", amount=Decimal("2500.00"), payment_mode="Cash", notes="Demo admission"))

        existing_due = session.scalar(select(TransactionORM).where(TransactionORM.member_id == demo_members[4].id).where(TransactionORM.tx_type == "Due_Payment"))
        if existing_due is None:
            session.add(TransactionORM(member_id=demo_members[4].id, staff_id=reception.id, supplement_id=None, tx_type="Due_Payment", amount=Decimal("2200.00"), payment_mode="bKash", notes="Demonstration pending due record"))

        if not session.scalar(select(AuditLogORM).where(AuditLogORM.action_type == "SEED_DATA")):
            session.add(AuditLogORM(actor_user_id=owner.id, action_type="SEED_DATA", target_entity="database", details="Idempotent demo seed initialized"))

    print("Fitnex seed data initialized successfully.")


if __name__ == "__main__":
    seed_data()
