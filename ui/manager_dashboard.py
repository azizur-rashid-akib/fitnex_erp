"""Manager and receptionist front-desk dashboard."""

from __future__ import annotations

import shutil
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Callable

import bcrypt
import flet as ft
from sqlalchemy import or_, select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import MemberORM, TransactionORM, UserORM
from models.member_service import MemberService
from models.person import Manager
from services.pdf_engine import FeeReceiptPDF, MemberCardPDF
from services.qr_service import QRService
from services.whatsapp_bridge import WhatsAppBridge
from ui.scanner_modal import QRScannerModal
from ui.theme import (
    ACCENT,
    BORDER,
    CANVAS,
    ERROR,
    SUCCESS,
    SURFACE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WARNING,
    action_button,
    show_snackbar,
    status_badge,
)


class ManagerDashboard:
    """Two-column reception workspace with defaulter watchlist."""

    def __init__(self, page: ft.Page, manager: Manager) -> None:
        if not isinstance(manager, Manager):
            raise PermissionError("ManagerDashboard requires a Manager role")
        self.page = page
        self.manager = manager
        self.settings = Settings()
        self.db = DatabaseManager()
        self.members_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Code")),
                ft.DataColumn(ft.Text("Name")),
                ft.DataColumn(ft.Text("Status")),
                ft.DataColumn(ft.Text("Expiry")),
                ft.DataColumn(ft.Text("Due (BDT)")),
                ft.DataColumn(ft.Text("Actions")),
            ],
            rows=[],
        )
        self.watchlist = ft.Column([], expand=True, scroll=ft.ScrollMode.ADAPTIVE, spacing=10)
        self._refresh_callback: Callable[..., None] | None = None

    def build(self) -> ft.Control:
        search = ft.TextField(
            label="Search name, phone, or code",
            expand=True,
            prefix_icon=ft.Icons.SEARCH,
            bgcolor=CANVAS,
            color=TEXT_PRIMARY,
        )

        def refresh(_: ft.ControlEvent | None = None, update_ui: bool = True) -> None:
            search_text = (search.value or "").strip()
            with self.db.get_session() as session:
                statement = select(MemberORM)
                if search_text:
                    like = f"%{search_text}%"
                    statement = statement.where(or_(MemberORM.full_name.ilike(like), MemberORM.phone.ilike(like), MemberORM.member_code.ilike(like)))
                members = list(session.scalars(statement.order_by(MemberORM.full_name)))
            self.members_table.rows.clear()
            for member in members:
                actions = ft.Row([
                    ft.TextButton("Print ID", on_click=lambda _, member_id=member.id: self._print_card(member_id)),
                    ft.TextButton("Renew / Due", on_click=lambda _, member_id=member.id: self._collect_payment(member_id)),
                    ft.TextButton("Details", on_click=lambda _, member_id=member.id: self._show_details(member_id)),
                ], spacing=2)
                self.members_table.rows.append(
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(member.member_code, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(member.full_name, color=TEXT_PRIMARY)),
                        ft.DataCell(status_badge(member.status)),
                        ft.DataCell(ft.Text(member.expiry_date.isoformat(), color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(f"{Decimal(str(member.due_balance)):,.2f}", color=ERROR if member.due_balance > 0 else TEXT_PRIMARY)),
                        ft.DataCell(actions),
                    ])
                )
            self._refresh_watchlist()
            if update_ui:
                self.page.update()

        self._refresh_callback = lambda: refresh(update_ui=True)
        search.on_change = lambda e: refresh(e, update_ui=True)

        left = ft.Column([
            ft.Text("Front Desk", size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ft.Row([
                action_button("+ New Member", icon=ft.Icons.PERSON_ADD, bgcolor=ACCENT, on_click=lambda _: self._open_new_member()),
                action_button("Scan Member Card (QR)", icon=ft.Icons.QR_CODE_SCANNER, bgcolor=BORDER, on_click=lambda _: QRScannerModal(self.page, self.manager, on_updated=self._refresh_all).open()),
                action_button("Freeze Membership", icon=ft.Icons.AC_UNIT, bgcolor=WARNING, on_click=lambda _: self._open_freeze()),
                search,
            ], spacing=8),
            ft.Container(
                expand=True,
                border=ft.Border.all(1, BORDER),
                border_radius=12,
                padding=8,
                content=ft.Column([ft.Row([self.members_table], scroll=ft.ScrollMode.ADAPTIVE)], expand=True, scroll=ft.ScrollMode.ADAPTIVE),
            ),
        ], expand=True, spacing=12)

        right = ft.Container(
            width=330,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=14,
            padding=12,
            content=ft.Column([
                ft.Row([ft.Icon(ft.Icons.WARNING_AMBER, color=ERROR), ft.Text("Defaulter Watchlist", size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)], spacing=8),
                self.watchlist,
            ], spacing=10, expand=True),
        )

        refresh(update_ui=False)
        return ft.Row([ft.Container(expand=True, content=left), right], expand=True, spacing=12)

    def _refresh_all(self) -> None:
        if callable(self._refresh_callback):
            self._refresh_callback()
        else:
            self._refresh_watchlist()
            self.page.update()

    def _refresh_watchlist(self) -> None:
        with self.db.get_session() as session:
            members = list(session.scalars(select(MemberORM).where(or_(MemberORM.status == "Expired", MemberORM.due_balance > 0)).order_by(MemberORM.due_balance.desc())))
        cards: list[ft.Control] = []
        today = date.today()
        for member in members:
            overdue = max(0, (today - member.expiry_date).days)
            due = Decimal(str(member.due_balance))
            photo_path = Path(member.photo_path or "")
            photo_control: ft.Control = ft.Container(
                width=90,
                height=90,
                border_radius=10,
                bgcolor=BORDER,
                alignment=ft.Alignment(0, 0),
                content=ft.Icon(ft.Icons.PERSON, size=38, color=TEXT_PRIMARY),
            )
            if photo_path.is_file():
                photo_control = ft.Image(src=str(photo_path), width=90, height=90, fit=ft.BoxFit.COVER, border_radius=10)

            def remind(_: ft.ControlEvent, member_id: int = member.id, days_overdue: int = overdue) -> None:
                with self.db.get_session() as session:
                    target = session.get(MemberORM, member_id)
                    if target:
                        message = WhatsAppBridge.due_reminder(target.full_name, self.settings.BRANDING.get("gym_name", "Fitnex Gym"), target.due_balance)
                        if days_overdue <= 0:
                            message += "\n" + WhatsAppBridge.expiry_reminder(target.full_name, self.settings.BRANDING.get("gym_name", "Fitnex Gym"), target.expiry_date)
                        WhatsAppBridge().open_chat(target.phone, message)

            cards.append(
                ft.Container(
                    border=ft.Border.all(2, ERROR),
                    border_radius=12,
                    bgcolor=CANVAS,
                    padding=10,
                    content=ft.Column([
                        photo_control,
                        ft.Text(member.full_name, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                        ft.Text(f"Overdue: {overdue} day(s)" if overdue else "Due balance", size=11, color=ERROR),
                        ft.Text(f"Due: BDT {due:,.2f}", weight=ft.FontWeight.BOLD, color=ERROR),
                        action_button("WhatsApp Remind", icon=ft.Icons.CHAT, bgcolor=SUCCESS, on_click=remind),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=5),
                )
            )
        if not cards:
            cards.append(ft.Container(padding=16, content=ft.Text("No expired or due-pending members.", color=TEXT_MUTED)))
        self.watchlist.controls = cards

    def _show_snackbar(self, message: str, variant: str = "success") -> None:
        show_snackbar(self.page, message, variant)

    def _open_new_member(self) -> None:
        name = ft.TextField(label="Full Name", bgcolor=CANVAS, color=TEXT_PRIMARY)
        phone = ft.TextField(label="Phone", bgcolor=CANVAS, color=TEXT_PRIMARY)
        package = ft.Dropdown(
            label="Package",
            value="1",
            options=[
                ft.dropdown.Option("1", "1 Month"),
                ft.dropdown.Option("3", "3 Months"),
                ft.dropdown.Option("6", "6 Months"),
                ft.dropdown.Option("12", "12 Months"),
            ],
        )
        paid = ft.TextField(label="Paid Amount (BDT)", value="0", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY)
        pin = ft.TextField(label="4-digit Member PIN", password=True, can_reveal_password=True, max_length=4, bgcolor=CANVAS, color=TEXT_PRIMARY)
        due = ft.TextField(label="Auto-calculated Due", read_only=True, value="0.00", bgcolor=CANVAS, color=TEXT_PRIMARY)
        photo_path = ft.TextField(label="Photo Path", read_only=True, expand=True, bgcolor=CANVAS, color=TEXT_PRIMARY)
        with self.db.get_session() as session:
            trainers = list(session.scalars(select(UserORM).where(UserORM.role == "Trainer", UserORM.is_active == True)))
        trainer = ft.Dropdown(label="Assigned Trainer", options=[ft.dropdown.Option(str(t.id), t.full_name) for t in trainers])
        message = ft.Text("", color=TEXT_MUTED)

        def calculate_due(_: ft.ControlEvent | None = None, update_ui: bool = True) -> None:
            try:
                months = int(package.value or "1")
                fee = Decimal(str(self.settings.PACKAGE_PRICES.get(months, 2200)))
                payment = Decimal(str(paid.value or "0"))
                due.value = f"{max(Decimal('0'), fee - payment):.2f}"
            except Exception:
                due.value = "0.00"
            if update_ui:
                self.page.update()

        calculate_due(update_ui=False)
        package.on_select = lambda e: calculate_due(e, update_ui=True)
        paid.on_change = lambda e: calculate_due(e, update_ui=True)

        picker = ft.FilePicker()

        async def pick_photo(_: ft.ControlEvent) -> None:
            files = await picker.pick_files(dialog_title="Select Member Photo", file_type=ft.FilePickerFileType.IMAGE, allow_multiple=False)
            if files:
                source = Path(files[0].path or "")
                if source.is_file():
                    target = self.settings.ASSETS_DIR / "photos" / source.name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                    photo_path.value = str(target)
                    self.page.update()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("New Member Onboarding", color=TEXT_PRIMARY),
            content=ft.Container(
                width=620,
                content=ft.Column([
                    name,
                    phone,
                    ft.Row([package, paid], spacing=8),
                    due,
                    trainer,
                    pin,
                    ft.Row([photo_path, action_button("Pick Photo", icon=ft.Icons.UPLOAD_FILE, bgcolor=BORDER, on_click=pick_photo)], spacing=8),
                    message,
                ], tight=True, scroll=ft.ScrollMode.ADAPTIVE, spacing=10),
            ),
        )

        def save_member(_: ft.ControlEvent) -> None:
            try:
                if not name.value or not phone.value:
                    raise ValueError("Name and phone are required")
                if len(pin.value or "") != 4 or not (pin.value or "").isdigit():
                    raise ValueError("Member PIN must be exactly 4 digits")
                if trainer.value is None:
                    raise ValueError("Select an assigned trainer")

                with self.db.get_session() as session:
                    member_count = len(list(session.scalars(select(MemberORM))))
                    member_code = f"FIT-{1001 + member_count}"
                    qr_token = QRService(self.settings).generate_token(1001 + member_count)
                    months = int(package.value or "1")
                    fee = Decimal(str(self.settings.PACKAGE_PRICES.get(months, 2200)))
                    payment = Decimal(paid.value or "0")
                    due_amount = max(Decimal("0"), fee - payment)
                    member = MemberORM(
                        member_code=member_code,
                        qr_token=qr_token,
                        full_name=name.value.strip(),
                        phone=phone.value.strip(),
                        photo_path=photo_path.value or None,
                        package_months=months,
                        monthly_fee=fee,
                        start_date=date.today(),
                        expiry_date=date.today() + timedelta(days=30 * months),
                        status="Active",
                        due_balance=due_amount,
                        member_pin_hash=bcrypt.hashpw((pin.value or "").encode("utf-8"), bcrypt.gensalt()).decode("utf-8"),
                        issued_by_user_id=self.manager.id,
                        assigned_trainer_id=int(trainer.value),
                    )
                    session.add(member)
                    session.flush()
                    member_id = member.id
                    session.add(TransactionORM(member_id=member.id, staff_id=self.manager.id, supplement_id=None, tx_type="Admission", amount=payment, payment_mode="Cash", notes=f"{months}-month admission"))

                QRService(self.settings).generate(qr_token)
                qr_path = self.settings.ASSETS_DIR / "qr_codes" / f"{qr_token}.png"
                card = MemberCardPDF(self.settings).generate(
                    {
                        "member_name": name.value,
                        "member_code": member_code,
                        "phone": phone.value,
                        "photo_path": photo_path.value or "",
                        "qr_path": str(qr_path),
                        "manager_name": self.manager.full_name,
                        "manager_id": str(self.manager.id),
                    },
                    self.settings.ASSETS_DIR / "pdfs" / f"{member_code}_card.pdf",
                )
                receipt = FeeReceiptPDF(self.settings).generate(
                    {
                        "member_name": name.value,
                        "member_code": member_code,
                        "tx_type": "Admission",
                        "paid_amount": f"{payment:.2f}",
                        "remaining_due": f"{due_amount:.2f}",
                        "new_expiry_date": (date.today() + timedelta(days=30 * months)).isoformat(),
                        "payment_mode": "Cash",
                    },
                    self.settings.ASSETS_DIR / "pdfs" / f"{member_code}_receipt.pdf",
                )
                MemberService(member_id, due_amount, qr_token, self.db).log_member_admission(self.manager, months, payment)
                MemberService(member_id, due_amount, qr_token, self.db).log_card_issue(self.manager)
                dialog.open = False
                self._refresh_all()
                self._show_snackbar(f"Member created: {member_code}; PDFs: {card.name}, {receipt.name}", "success")
            except Exception as exc:
                message.value = str(exc)
                message.color = ERROR
                self.page.update()

        dialog.actions = [
            ft.TextButton("Cancel", on_click=lambda _: self._close_dialog(dialog)),
            action_button("Create Member", icon=ft.Icons.CHECK, bgcolor=ACCENT, on_click=save_member),
        ]
        self.page.show_dialog(dialog)

    def _close_dialog(self, dialog: ft.AlertDialog) -> None:
        dialog.open = False
        self.page.update()

    def _open_freeze(self) -> None:
        member_code = ft.TextField(label="Member Code", bgcolor=CANVAS, color=TEXT_PRIMARY)
        reason = ft.Dropdown(label="Reason", value="Exam", options=[ft.dropdown.Option("Exam"), ft.dropdown.Option("Illness"), ft.dropdown.Option("Travel"), ft.dropdown.Option("Injury")])
        days = ft.TextField(label="Freeze Days", value="10", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY)
        pin = ft.TextField(label="Manager Secret PIN", password=True, can_reveal_password=True, max_length=4, bgcolor=CANVAS, color=TEXT_PRIMARY)
        message = ft.Text("", color=ERROR)
        dialog = ft.AlertDialog(modal=True, title=ft.Text("Freeze Membership", color=TEXT_PRIMARY), content=ft.Container(width=420, content=ft.Column([member_code, reason, days, pin, message], tight=True, spacing=10)))

        def apply(_: ft.ControlEvent) -> None:
            try:
                with self.db.get_session() as session:
                    member = session.scalar(select(MemberORM).where(MemberORM.member_code == (member_code.value or "").strip()))
                    if member is None:
                        raise LookupError("Member not found")
                    member_id = member.id
                service = MemberService(member_id, db_manager=self.db)
                service.apply_membership_freeze(member_id, int(days.value or "0"), reason.value or "", self.manager, pin.value or "")
                dialog.open = False
                self._refresh_all()
                self._show_snackbar("Membership frozen successfully", "success")
            except Exception as exc:
                message.value = str(exc)
                message.color = ERROR
                self.page.update()

        pin.on_submit = apply
        dialog.actions = [
            ft.TextButton("Cancel", on_click=lambda _: self._close_dialog(dialog)),
            action_button("Apply Freeze", icon=ft.Icons.AC_UNIT, bgcolor=WARNING, on_click=apply),
        ]
        self.page.show_dialog(dialog)

    def _print_card(self, member_id: int) -> None:
        try:
            with self.db.get_session() as session:
                member = session.get(MemberORM, member_id)
                if member is None:
                    self._show_snackbar("Member not found", "error")
                    return
                qr_path = QRService(self.settings).generate(member.qr_token)
                output = self.settings.ASSETS_DIR / "pdfs" / f"{member.member_code}_card.pdf"
                MemberCardPDF(self.settings).generate(
                    {
                        "member_name": member.full_name,
                        "member_code": member.member_code,
                        "phone": member.phone,
                        "photo_path": member.photo_path or "",
                        "qr_path": str(qr_path),
                        "manager_name": self.manager.full_name,
                        "manager_id": str(self.manager.id),
                    },
                    output,
                )
            self._show_snackbar(f"ID card generated: {output.name}", "success")
        except Exception as exc:
            self._show_snackbar(f"Failed to generate ID card: {exc}", "error")

    def _collect_payment(self, member_id: int) -> None:
        amount = ft.TextField(label="Payment / Renewal Amount (BDT)", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY)
        mode = ft.Dropdown(label="Payment Mode", value="Cash", options=[ft.dropdown.Option("Cash"), ft.dropdown.Option("bKash"), ft.dropdown.Option("Card")])
        message = ft.Text("", color=TEXT_MUTED)
        dialog = ft.AlertDialog(modal=True, title=ft.Text("Collect Renewal / Due", color=TEXT_PRIMARY), content=ft.Container(width=420, content=ft.Column([amount, mode, message], tight=True, spacing=10)))

        def collect(_: ft.ControlEvent) -> None:
            try:
                value = Decimal(amount.value or "0")
                if value <= 0:
                    raise ValueError("Payment amount must be positive")
                with self.db.get_session() as session:
                    member = session.get(MemberORM, member_id)
                    if member is None:
                        raise LookupError("Member not found")
                    service = MemberService(member_id, member.due_balance, member.qr_token, self.db)
                    remaining = service.pay_due(value, self.manager, mode.value or "Cash")
                    service.log_card_issue(self.manager)
                dialog.open = False
                self._refresh_all()
                self._show_snackbar(f"Payment collected. Remaining due: BDT {remaining:,.2f}", "success")
            except Exception as exc:
                message.value = str(exc)
                message.color = ERROR
                self.page.update()

        amount.on_submit = collect
        dialog.actions = [
            ft.TextButton("Cancel", on_click=lambda _: self._close_dialog(dialog)),
            action_button("Collect", icon=ft.Icons.PAYMENTS, bgcolor=SUCCESS, on_click=collect),
        ]
        self.page.show_dialog(dialog)

    def _show_details(self, member_id: int) -> None:
        with self.db.get_session() as session:
            member = session.get(MemberORM, member_id)
            if member is None:
                self._show_snackbar("Member not found", "error")
                return
            trainer = session.get(UserORM, member.assigned_trainer_id) if member.assigned_trainer_id else None
            info = {
                "id": member.id,
                "name": member.full_name,
                "code": member.member_code,
                "phone": member.phone,
                "status": member.status,
                "package": member.package_months,
                "start": member.start_date.isoformat(),
                "expiry": member.expiry_date.isoformat(),
                "due": Decimal(str(member.due_balance)),
                "qr_token": member.qr_token,
                "trainer": trainer.full_name if trainer else "Not Assigned",
            }

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Row([ft.Text(info["name"], color=TEXT_PRIMARY, expand=True), status_badge(info["status"])], spacing=10),
            content=ft.Container(
                width=440,
                content=ft.Column([
                    ft.Text(f"Member Code: {info['code']}", color=TEXT_PRIMARY, weight=ft.FontWeight.W_600),
                    ft.Text(f"Phone: {info['phone']}", color=TEXT_MUTED),
                    ft.Text(f"Package: {info['package']} month(s)", color=TEXT_MUTED),
                    ft.Text(f"Start Date: {info['start']}", color=TEXT_MUTED),
                    ft.Text(f"Expiry Date: {info['expiry']}", color=TEXT_PRIMARY),
                    ft.Text(f"Pending Due: BDT {info['due']:,.2f}", color=ERROR if info["due"] > 0 else SUCCESS, weight=ft.FontWeight.BOLD),
                    ft.Text(f"Assigned Trainer: {info['trainer']}", color=TEXT_MUTED),
                    ft.Text(f"QR Token: {info['qr_token']}", color=ACCENT),
                ], tight=True, spacing=6),
            ),
        )

        def print_and_close(_: ft.ControlEvent) -> None:
            dialog.open = False
            self.page.update()
            self._print_card(info["id"])

        def pay_and_close(_: ft.ControlEvent) -> None:
            dialog.open = False
            self.page.update()
            self._collect_payment(info["id"])

        dialog.actions = [
            ft.TextButton("Close", on_click=lambda _: self._close_dialog(dialog)),
            action_button("Print ID Card", icon=ft.Icons.BADGE, bgcolor=BORDER, on_click=print_and_close),
            action_button("Collect Payment", icon=ft.Icons.PAYMENTS, bgcolor=SUCCESS, on_click=pay_and_close),
        ]
        self.page.show_dialog(dialog)


__all__ = ["ManagerDashboard"]
