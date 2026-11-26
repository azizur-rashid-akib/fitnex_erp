"""Staff and member authentication login view."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import bcrypt
import flet as ft
from sqlalchemy import select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import MemberORM, UserORM
from models.person import Manager, Member, Owner, Person, Trainer
from services.audit_logger import AuditLogger
from ui.theme import (
    ACCENT,
    BACKGROUND,
    BORDER,
    CANVAS,
    ERROR,
    SUCCESS,
    SURFACE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    action_button,
)


class LoginView:
    """Authenticate staff or member users and instantiate the OOP role."""

    def __init__(self, page: ft.Page, on_authenticated: Callable[[Person], None]) -> None:
        self.page = page
        self.on_authenticated = on_authenticated
        self.settings = Settings()
        self.db = DatabaseManager()

    def build(self) -> ft.Control:
        branding = self.settings.BRANDING
        gym_name = str(branding.get("gym_name", "Fitnex Gym"))
        logo_path = Path(str(branding.get("logo_path", "")))
        message = ft.Text("", color=ERROR)

        username = ft.TextField(
            label="Username",
            prefix_icon=ft.Icons.PERSON,
            bgcolor=CANVAS,
            color=TEXT_PRIMARY,
            border=ft.OutlineInputBorder(side=ft.BorderSide(color=BORDER)),
        )
        password = ft.TextField(
            label="Password",
            password=True,
            can_reveal_password=True,
            prefix_icon=ft.Icons.LOCK,
            bgcolor=CANVAS,
            color=TEXT_PRIMARY,
            border=ft.OutlineInputBorder(side=ft.BorderSide(color=BORDER)),
        )
        member_code = ft.TextField(
            label="Member Code",
            prefix_icon=ft.Icons.BADGE,
            bgcolor=CANVAS,
            color=TEXT_PRIMARY,
            border=ft.OutlineInputBorder(side=ft.BorderSide(color=BORDER)),
        )
        pin = ft.TextField(
            label="4-digit PIN",
            password=True,
            can_reveal_password=True,
            prefix_icon=ft.Icons.PIN,
            bgcolor=CANVAS,
            color=TEXT_PRIMARY,
            border=ft.OutlineInputBorder(side=ft.BorderSide(color=BORDER)),
            max_length=4,
        )

        def staff_login(_: ft.ControlEvent) -> None:
            try:
                with self.db.get_session() as session:
                    user = session.scalar(select(UserORM).where(UserORM.username == (username.value or "").strip()))
                    if user is None or not user.is_active or not bcrypt.checkpw((password.value or "").encode("utf-8"), user.password_hash.encode("utf-8")):
                        raise PermissionError("Invalid username or password")

                    role_map = {
                        "Owner": lambda: Owner(user.id, user.full_name),
                        "Trainer": lambda: Trainer(user.id, user.full_name),
                        "Manager": lambda: Manager(user.id, user.full_name, secret_pin_hash=user.secret_pin_hash),
                    }
                    if user.role not in role_map:
                        raise PermissionError(f"Unsupported role: {user.role}")
                    person = role_map[user.role]()
                    AuditLogger(self.db).log_action(user.id, "LOGIN", "Staff Session", f"{user.username} logged in")
                self.on_authenticated(person)
            except (PermissionError, ValueError) as exc:
                message.value = str(exc)
                message.color = ERROR
                self.page.update()

        def member_login(_: ft.ControlEvent) -> None:
            code = (member_code.value or "").strip()
            raw_pin = pin.value or ""
            if len(raw_pin) != 4:
                message.value = "Enter a valid 4-digit PIN"
                message.color = ERROR
                self.page.update()
                return
            try:
                with self.db.get_session() as session:
                    member = session.scalar(select(MemberORM).where(MemberORM.member_code == code))
                    if member is None or not bcrypt.checkpw(raw_pin.encode("utf-8"), member.member_pin_hash.encode("utf-8")):
                        raise PermissionError("Invalid member code or PIN")
                    person = Member(member.id, member.full_name, member.phone, member.member_code, member.qr_token)
                    AuditLogger(self.db).log_action(member.issued_by_user_id, "MEMBER_PORTAL_LOGIN", f"Member:{member.member_code}", "Member accessed the portal")
                self.on_authenticated(person)
            except (PermissionError, ValueError) as exc:
                message.value = str(exc)
                message.color = ERROR
                self.page.update()

        password.on_submit = staff_login
        pin.on_submit = member_login

        branding_control: ft.Control = ft.Icon(ft.Icons.FITNESS_CENTER, size=54, color=ACCENT)
        if logo_path.is_file():
            branding_control = ft.Image(src=str(logo_path), width=80, height=80, fit=ft.BoxFit.CONTAIN)

        staff_tab = ft.Container(
            padding=16,
            content=ft.Column([
                username,
                password,
                action_button("Sign In", icon=ft.Icons.LOGIN, bgcolor=ACCENT, on_click=staff_login),
            ], spacing=12),
        )
        member_tab = ft.Container(
            padding=16,
            content=ft.Column([
                member_code,
                pin,
                action_button("Open Member Portal", icon=ft.Icons.QR_CODE, bgcolor=SUCCESS, on_click=member_login),
            ], spacing=12),
        )

        def clear_message(_: ft.ControlEvent) -> None:
            if message.value:
                message.value = ""
                self.page.update()

        tabs = ft.Tabs(
            selected_index=0,
            length=2,
            expand=True,
            on_change=clear_message,
            content=ft.Column([
                ft.TabBar(tabs=[ft.Tab(label="Staff Login"), ft.Tab(label="Member Portal")]),
                ft.TabBarView(expand=True, controls=[staff_tab, member_tab]),
            ], expand=True),
        )

        return ft.Container(
            expand=True,
            bgcolor=BACKGROUND,
            alignment=ft.Alignment(0, 0),
            content=ft.Container(
                width=780,
                height=440,
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                border_radius=20,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Row([
                    ft.Container(
                        expand=True,
                        bgcolor=CANVAS,
                        padding=30,
                        content=ft.Column(
                            [
                                branding_control,
                                ft.Text(gym_name, size=26, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY, text_align=ft.TextAlign.CENTER),
                                ft.Text("Offline-first gym management", color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=10,
                        ),
                    ),
                    ft.Container(
                        expand=True,
                        padding=24,
                        content=ft.Column([ft.Text("Welcome Back", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), tabs, message], spacing=12, expand=True),
                    ),
                ], spacing=0, expand=True),
            ),
        )
