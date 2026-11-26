"""Dual-mode USB and webcam member QR verification modal."""

from __future__ import annotations

import re
import time
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Callable

import flet as ft
from sqlalchemy import select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import MemberORM, UserORM
from models.member_service import MemberService
from models.person import Manager
from services.webcam_scanner import WebcamScanner
from services.whatsapp_bridge import WhatsAppBridge
from ui.theme import (
    ACCENT,
    BACKGROUND,
    BORDER,
    CANVAS,
    ERROR,
    ERROR_BANNER,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WARNING,
    action_button,
    show_snackbar,
)


class QRScannerModal:
    """Verify static QR tokens live against SQLAlchemy member records."""

    TOKEN_PATTERN = re.compile(r"^FITNEX-[A-Z0-9]{4}$")

    def __init__(self, page: ft.Page, manager: Manager, on_updated: Callable[[], None] | None = None) -> None:
        self.page = page
        self.manager = manager
        self.on_updated = on_updated
        self.settings = Settings()
        self.db = DatabaseManager()
        self.scanner: WebcamScanner | None = None
        self.preview = ft.Image(
            src="data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs=",
            width=560,
            height=320,
            fit=ft.BoxFit.CONTAIN,
            visible=False,
        )

    def open(self) -> None:
        """Display the scanner dialog with auto-focused USB mode."""
        signal = ft.Container(
            bgcolor=BORDER,
            border_radius=12,
            padding=16,
            alignment=ft.Alignment(0, 0),
            content=ft.Text("READY - SCAN A MEMBER CARD", size=20, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY, text_align=ft.TextAlign.CENTER),
        )
        photo = ft.Container(
            width=180,
            height=180,
            border_radius=12,
            bgcolor=BORDER,
            alignment=ft.Alignment(0, 0),
            content=ft.Icon(ft.Icons.PERSON, size=74, color=TEXT_PRIMARY),
        )
        member_name = ft.Text("Waiting for card", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)
        member_code = ft.Text("", color=TEXT_MUTED)
        expiry = ft.Text("Expiry: -", color=TEXT_PRIMARY)
        dues = ft.Text("Due: BDT 0.00", size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)
        issuer = ft.Text("Issued By: -", color=TEXT_MUTED)
        usb_input = ft.TextField(
            label="USB Scanner / Enter token",
            hint_text="FITNEX-1001",
            border=ft.OutlineInputBorder(side=ft.BorderSide(color=ACCENT)),
            bgcolor=CANVAS,
            color=TEXT_PRIMARY,
            autofocus=True,
            expand=True,
        )
        status_message = ft.Text("", color=TEXT_MUTED)
        result_member_id: int | None = None

        collect_button = action_button("Collect Due Now", icon=ft.Icons.PAYMENTS, bgcolor=SUCCESS, visible=False)
        whatsapp_button = action_button("Send WhatsApp Alert", icon=ft.Icons.CHAT, bgcolor=SUCCESS, visible=False)

        def close_dialog(_: ft.ControlEvent | None = None) -> None:
            if self.scanner:
                self.scanner.stop()
                self.scanner = None
            dialog.open = False
            self.page.update()

        def collect_due(_: ft.ControlEvent) -> None:
            nonlocal result_member_id
            if result_member_id is None:
                return
            amount_field = ft.TextField(label="Payment Amount (BDT)", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY)
            payment_mode = ft.Dropdown(label="Payment Mode", value="Cash", options=[ft.dropdown.Option("Cash"), ft.dropdown.Option("bKash"), ft.dropdown.Option("Card")])
            payment_message = ft.Text("", color=ERROR)

            def close_payment(_: ft.ControlEvent | None = None) -> None:
                payment_dialog.open = False
                self.page.update()

            def submit_payment(_: ft.ControlEvent) -> None:
                try:
                    amount = Decimal(amount_field.value or "0")
                    if amount <= 0:
                        raise ValueError("Payment amount must be positive")
                    with self.db.get_session() as session:
                        member = session.get(MemberORM, result_member_id)
                        if member is None:
                            raise LookupError("Member not found")
                        qr_token = member.qr_token
                        service = MemberService(member.id, member.due_balance, qr_token, self.db)
                        remaining = service.pay_due(amount, self.manager, payment_mode.value or "Cash")
                    payment_dialog.open = False
                    verify_token(qr_token)
                    status_message.value = f"Due payment recorded. Remaining: BDT {remaining:.2f}"
                    status_message.color = SUCCESS
                    if callable(self.on_updated):
                        self.on_updated()
                    show_snackbar(self.page, f"Due payment recorded. Remaining: BDT {remaining:,.2f}", "success")
                    self.page.update()
                except Exception as exc:
                    payment_message.value = str(exc)
                    self.page.update()

            amount_field.on_submit = submit_payment
            payment_dialog = ft.AlertDialog(
                modal=True,
                title=ft.Text("Collect Due", color=TEXT_PRIMARY),
                content=ft.Container(width=380, content=ft.Column([amount_field, payment_mode, payment_message], tight=True, spacing=10)),
                actions=[
                    ft.TextButton("Cancel", on_click=close_payment),
                    action_button("Collect", icon=ft.Icons.PAYMENTS, bgcolor=SUCCESS, on_click=submit_payment),
                ],
            )
            self.page.show_dialog(payment_dialog)

        def verify_token(token: str) -> None:
            nonlocal result_member_id
            normalized = token.strip().upper()
            if not self.TOKEN_PATTERN.fullmatch(normalized):
                status_message.value = "Invalid QR token format"
                status_message.color = ERROR
                self.page.update()
                return

            started = time.monotonic()
            with self.db.get_session() as session:
                member = session.scalar(select(MemberORM).where(MemberORM.qr_token == normalized))
                if member is None:
                    result_member_id = None
                    signal.bgcolor = ERROR_BANNER
                    signal.content = ft.Text("UNKNOWN CARD - NO MEMBER RECORD", size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY, text_align=ft.TextAlign.CENTER)
                    member_name.value = "Unknown Member"
                    member_code.value = normalized
                    expiry.value = "Expiry: -"
                    dues.value = "Due: BDT 0.00"
                    issuer.value = "Issued By: -"
                    collect_button.visible = False
                    whatsapp_button.visible = False
                    photo.content = ft.Icon(ft.Icons.PERSON_OFF, size=74, color=TEXT_PRIMARY)
                    status_message.value = f"Verification completed in {(time.monotonic() - started) * 1000:.0f} ms"
                    status_message.color = TEXT_MUTED
                    self.page.update()
                    return

                result_member_id = member.id
                due = Decimal(str(member.due_balance))
                live_expiry = member.expiry_date
                member_name.value = member.full_name
                member_code.value = f"{member.member_code} | {member.qr_token}"
                expiry.value = f"Live Expiry: {live_expiry.isoformat()}"
                dues.value = f"Due: BDT {due:,.2f}"
                issuer_record = session.get(UserORM, member.issued_by_user_id)
                issuer.value = f"Issued By: {issuer_record.full_name if issuer_record else 'Unknown'} (ID: {member.issued_by_user_id})"

                if member.status == "Frozen":
                    signal.bgcolor = WARNING
                    signal.content = ft.Text("MEMBERSHIP FROZEN", size=26, weight=ft.FontWeight.BOLD, color=BACKGROUND, text_align=ft.TextAlign.CENTER)
                    collect_button.visible = due > 0
                    whatsapp_button.visible = True
                elif member.status == "Expired" or due > 0 or live_expiry < date.today():
                    signal.bgcolor = ERROR_BANNER
                    signal.content = ft.Text("EXPIRED / DUES PENDING - STOP", size=26, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY, text_align=ft.TextAlign.CENTER)
                    collect_button.visible = due > 0
                    whatsapp_button.visible = True
                else:
                    signal.bgcolor = SUCCESS
                    signal.content = ft.Text("ACTIVE - ACCESS GRANTED", size=26, weight=ft.FontWeight.BOLD, color=BACKGROUND, text_align=ft.TextAlign.CENTER)
                    collect_button.visible = False
                    whatsapp_button.visible = False

                photo_path = Path(member.photo_path or "")
                if photo_path.is_file():
                    photo.content = ft.Image(src=str(photo_path), width=180, height=180, fit=ft.BoxFit.COVER, border_radius=12)
                else:
                    photo.content = ft.Icon(ft.Icons.PERSON, size=74, color=TEXT_PRIMARY)

                status_message.value = f"Live verification in {(time.monotonic() - started) * 1000:.0f} ms"
                status_message.color = TEXT_MUTED
            self.page.update()

        def usb_submit(_: ft.ControlEvent) -> None:
            verify_token(usb_input.value or "")
            usb_input.value = ""
            self.page.update()

        usb_input.on_submit = usb_submit

        def on_frame(frame_b64: bytes) -> None:
            self.preview.src = frame_b64
            self.preview.visible = True
            self.page.update()

        def toggle_webcam(_: ft.ControlEvent) -> None:
            if self.scanner:
                self.scanner.stop()
                self.scanner = None
                self.preview.visible = False
                webcam_button.content = "Start PC Webcam"
                webcam_button.icon = ft.Icons.VIDEOCAM
            else:
                self.scanner = WebcamScanner(on_token_detected=verify_token, on_frame=on_frame, debounce_seconds=2.0)
                if not self.scanner.start():
                    self.scanner = None
                    status_message.value = "Webcam unavailable - use USB scanner or manual token"
                    status_message.color = ERROR
                else:
                    webcam_button.content = "Stop PC Webcam"
                    webcam_button.icon = ft.Icons.VIDEOCAM_OFF
            self.page.update()

        def send_whatsapp(_: ft.ControlEvent) -> None:
            nonlocal result_member_id
            if result_member_id is None:
                return
            with self.db.get_session() as session:
                member = session.get(MemberORM, result_member_id)
                if member:
                    gym_name = str(self.settings.BRANDING.get("gym_name", "Fitnex Gym"))
                    message = WhatsAppBridge.due_reminder(member.full_name, gym_name, member.due_balance)
                    if member.status == "Expired":
                        message += "\n" + WhatsAppBridge.expiry_reminder(member.full_name, gym_name, member.expiry_date)
                    WhatsAppBridge().open_chat(member.phone, message)

        whatsapp_button.on_click = send_whatsapp
        collect_button.on_click = collect_due
        webcam_button = action_button("Start PC Webcam", icon=ft.Icons.VIDEOCAM, bgcolor=BORDER, on_click=toggle_webcam)

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Dynamic Member Card Verification", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            content=ft.Container(
                width=1000,
                content=ft.Column([
                    ft.Row([usb_input, webcam_button], spacing=10),
                    self.preview,
                    signal,
                    ft.Row([
                        photo,
                        ft.Column([member_name, member_code, expiry, dues, issuer, ft.Row([collect_button, whatsapp_button], spacing=8)], spacing=5, expand=True),
                    ], spacing=16),
                    status_message,
                ], tight=True, scroll=ft.ScrollMode.ADAPTIVE, spacing=12),
            ),
            actions=[ft.TextButton("Close", on_click=close_dialog)],
            on_dismiss=lambda _: close_dialog(),
        )
        self.page.show_dialog(dialog)
