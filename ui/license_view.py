"""Fitnex hardware-license activation view."""

from __future__ import annotations

import flet as ft

from config.license_manager import LicenseManager
from ui.theme import ACCENT, BACKGROUND, BORDER, ERROR, SUCCESS, SURFACE, TEXT_MUTED, TEXT_PRIMARY


class LicenseView:
    """Collect and activate a machine-bound license key."""

    def __init__(self, page: ft.Page, on_activated: callable) -> None:
        self.page = page
        self.on_activated = on_activated
        self.manager = LicenseManager()

    def build(self) -> ft.Control:
        machine_id = ft.TextField(
            value=self.manager.get_machine_id(),
            read_only=True,
            width=520,
            bgcolor=BACKGROUND,
            border_color=BORDER,
            color=TEXT_PRIMARY,
        )
        key_input = ft.TextField(
            label="License Key",
            password=True,
            can_reveal_password=True,
            width=520,
            border_color=BORDER,
        )
        message = ft.Text("", color=TEXT_MUTED)

        def copy_machine_id(_: ft.ControlEvent) -> None:
            self.page.set_clipboard(machine_id.value or "")
            message.value = "Machine ID copied to clipboard"
            message.color = SUCCESS
            self.page.update()

        def activate(_: ft.ControlEvent) -> None:
            if self.manager.activate_license(key_input.value or ""):
                message.value = "License activated successfully"
                message.color = SUCCESS
                self.page.update()
                self.on_activated()
            else:
                message.value = "Invalid license key for this PC"
                message.color = ERROR
                self.page.update()

        return ft.Container(
            expand=True,
            bgcolor=BACKGROUND,
            alignment=ft.Alignment(0, 0),
            content=ft.Container(
                width=620,
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                border_radius=18,
                padding=30,
                content=ft.Column([
                    ft.Text("Fitnex ERP License", size=26, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ft.Text("This Windows PC is not activated.", color=TEXT_MUTED),
                    ft.Divider(color=BORDER),
                    ft.Text("Machine ID", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ft.Row([machine_id, ft.IconButton(icon=ft.Icons.COPY, tooltip="Copy Machine ID", on_click=copy_machine_id)], spacing=8),
                    key_input,
                    ft.ElevatedButton("Activate License", icon=ft.Icons.VPN_KEY, bgcolor=ACCENT, color=BACKGROUND, on_click=activate),
                    message,
                ], spacing=14),
            ),
        )
