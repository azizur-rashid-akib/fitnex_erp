"""Fitnex ERP desktop application entry point."""

from __future__ import annotations

import flet as ft

from config.license_manager import LicenseManager
from models.person import Person
from services.local_portal_server import LocalPortalServer
from ui.app_shell import AppShell
from ui.license_view import LicenseView
from ui.login_view import LoginView
from ui.theme import BACKGROUND, fitnex_theme


def main(page: ft.Page) -> None:
    """Configure and launch the Fitnex desktop page."""
    page.title = "Fitnex ERP"
    page.bgcolor = BACKGROUND
    page.theme_mode = ft.ThemeMode.DARK
    theme = fitnex_theme()
    page.theme = theme
    page.dark_theme = theme
    page.padding = 0
    page.window.width = 1360
    page.window.height = 820
    page.window.resizable = True

    portal = LocalPortalServer()
    portal.start()

    def show_login() -> None:
        def authenticated(person: Person) -> None:
            show_shell(person)

        page.clean()
        page.add(LoginView(page, authenticated).build())

    def show_shell(person: Person) -> None:
        page.clean()
        page.add(AppShell(page, person, show_login).build())

    if LicenseManager().is_licensed():
        show_login()
    else:
        page.clean()
        page.add(LicenseView(page, show_login).build())


if __name__ == "__main__":
    ft.run(main)
