"""Permission-driven desktop navigation shell."""

from __future__ import annotations

from typing import Callable

import flet as ft

from config.settings import Settings
from models.person import Manager, Member, Owner, Person, Trainer
from services.backup_service import BackupService
from ui.manager_dashboard import ManagerDashboard
from ui.member_portal import MemberPortalView
from ui.owner_dashboard import OwnerDashboard
from ui.pos_view import MiniPOSView
from ui.scanner_modal import QRScannerModal
from ui.theme import (
    ACCENT,
    BACKGROUND,
    BORDER,
    ERROR,
    INFO_SURFACE,
    SUCCESS,
    SURFACE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    show_snackbar,
    status_badge,
)
from ui.trainer_dashboard import TrainerDashboard


class AppShell:
    """Render the fixed Fitnex navigation rail and permission-routed views."""

    def __init__(self, page: ft.Page, current_user: Person, on_logout: Callable[[], None]) -> None:
        self.page = page
        self.current_user = current_user
        self.on_logout = on_logout
        self.settings = Settings()

    def build(self) -> ft.Control:
        content = ft.Column(expand=True)

        permission_icons = {
            "financial_analytics": (ft.Icons.ATTACH_MONEY, "Financial Overview"),
            "profit_graphs": (ft.Icons.INSIGHTS, "Profit & Revenue"),
            "staff_management": (ft.Icons.GROUP, "Staff & Pricing"),
            "package_pricing": (ft.Icons.PRICE_CHANGE, "Package Pricing"),
            "white_label_settings": (ft.Icons.BRANDING_WATERMARK, "White-Label Settings"),
            "audit_logs_read_only": (ft.Icons.HISTORY, "Secret Audit Log"),
            "hybrid_backup": (ft.Icons.BACKUP, "Hybrid Backup"),
            "member_onboarding": (ft.Icons.PERSON_ADD, "Member Onboarding"),
            "card_printing": (ft.Icons.BADGE, "Card Printing"),
            "qr_scanning": (ft.Icons.QR_CODE_SCANNER, "Scan Member Card"),
            "freeze_requests": (ft.Icons.AC_UNIT, "Freeze Membership"),
            "defaulter_watchlist": (ft.Icons.PERSON_SEARCH, "Defaulter Watchlist"),
            "mini_pos": (ft.Icons.SHOPPING_CART, "Mini-POS"),
            "assigned_members": (ft.Icons.SUPERVISOR_ACCOUNT, "Assigned Members"),
            "bmi_body_measurements": (ft.Icons.MONITOR_WEIGHT, "Body Metrics & BMI"),
            "workout_diet_templates": (ft.Icons.FITNESS_CENTER, "Workout & Diet"),
            "fitness_history": (ft.Icons.TIMELINE, "Fitness History"),
            "own_profile": (ft.Icons.PERSON, "My Profile"),
            "membership_status": (ft.Icons.CALENDAR_MONTH, "Membership Status"),
            "freeze_status": (ft.Icons.AC_UNIT, "Freeze Status"),
            "pending_dues": (ft.Icons.RECEIPT_LONG, "Pending Dues"),
            "workout_diet_view": (ft.Icons.RESTAURANT_MENU, "Workout & Diet"),
            "weight_chart": (ft.Icons.TIMELINE, "Weight Progress"),
        }

        owner_tab_map = {
            "financial_analytics": 0,
            "profit_graphs": 0,
            "staff_management": 1,
            "package_pricing": 1,
            "audit_logs_read_only": 2,
            "white_label_settings": 3,
            "hybrid_backup": 3,
        }

        def navigate(permission: str) -> None:
            if permission == "mini_pos":
                content.controls = [MiniPOSView(self.page, self.current_user).build()]
                content.update()
                return

            if isinstance(self.current_user, Owner):
                tab_index = owner_tab_map.get(permission, 0)
                content.controls = [OwnerDashboard(self.page, self.current_user).build(initial_tab=tab_index)]
                content.update()
            elif isinstance(self.current_user, Manager):
                dashboard = ManagerDashboard(self.page, self.current_user)
                content.controls = [dashboard.build()]
                content.update()
                if permission == "qr_scanning":
                    QRScannerModal(self.page, self.current_user).open()
                elif permission == "freeze_requests":
                    dashboard._open_freeze()
            elif isinstance(self.current_user, Trainer):
                tab_index = 1 if permission == "workout_diet_templates" else 0
                content.controls = [TrainerDashboard(self.page, self.current_user).build(initial_tab=tab_index)]
                content.update()
            elif isinstance(self.current_user, Member):
                content.controls = [MemberPortalView(self.page, self.current_user).build()]
                content.update()

        permissions = self.current_user.get_dashboard_permissions()
        nav_destinations: list[ft.NavigationRailDestination] = []
        for permission in permissions:
            icon, label = permission_icons.get(permission, (ft.Icons.DASHBOARD, permission.replace("_", " ").title()))
            nav_destinations.append(
                ft.NavigationRailDestination(
                    icon=ft.Icon(icon, color=TEXT_MUTED),
                    selected_icon=ft.Icon(icon, color=BACKGROUND),
                    label=label,
                )
            )

        rail = ft.NavigationRail(
            selected_index=0,
            min_width=210,
            extended=True,
            bgcolor=SURFACE,
            leading=ft.Container(padding=12, content=ft.Text("FITNEX ERP", weight=ft.FontWeight.BOLD, color=ACCENT)),
            destinations=nav_destinations,
            on_change=lambda event: navigate(permissions[event.control.selected_index or 0]),
        )

        db_pill = ft.Container(
            bgcolor=INFO_SURFACE,
            border=ft.Border.all(1, ACCENT),
            border_radius=999,
            padding=ft.Padding.symmetric(horizontal=12, vertical=6),
            content=ft.Text("SQLite Local" if self.settings.DB_MODE == "sqlite" else "MySQL XAMPP", size=11, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
        )

        backup_message = ft.Text("", size=11, color=TEXT_MUTED, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)

        def backup(_: ft.ControlEvent) -> None:
            try:
                path = BackupService().create_snapshot()
                backup_message.value = f"Backup: {path.name}"
                backup_message.color = SUCCESS
                show_snackbar(self.page, f"Backup created: {path.name}", "success")
            except Exception as exc:
                backup_message.value = f"Backup failed: {exc}"
                backup_message.color = ERROR
                show_snackbar(self.page, f"Backup failed: {exc}", "error")
            self.page.update()

        can_backup = "hybrid_backup" in permissions or "member_onboarding" in permissions
        top_actions: list[ft.Control] = [db_pill]
        if can_backup:
            top_actions.extend([
                ft.TextButton("Backup", icon=ft.Icons.BACKUP, on_click=backup),
                ft.Container(max_width=200, content=backup_message),
            ])

        if isinstance(self.current_user, (Owner, Manager)):
            from services.local_portal_server import LocalPortalServer

            portal = LocalPortalServer(self.settings)
            portal_qr_path = portal.generate_portal_qr()

            def show_portal_qr(_: ft.ControlEvent) -> None:
                def close_portal(_: ft.ControlEvent) -> None:
                    qr_dialog.open = False
                    self.page.update()

                qr_dialog = ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Gym Wi-Fi Member Portal", color=TEXT_PRIMARY),
                    content=ft.Column([
                        ft.Text(portal.lan_url, selectable=True, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                        ft.Image(src=portal_qr_path, width=280, height=280, fit=ft.BoxFit.CONTAIN),
                        ft.Text("Scan or print this QR for wall use.", color=TEXT_MUTED),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, tight=True),
                    actions=[ft.TextButton("Close", on_click=close_portal)],
                )
                self.page.show_dialog(qr_dialog)

            top_actions.append(ft.TextButton("Gym Wi-Fi Portal QR", icon=ft.Icons.QR_CODE_2, on_click=show_portal_qr))

        top_bar = ft.Container(
            height=68,
            bgcolor=SURFACE,
            border=ft.Border.only(bottom=ft.BorderSide(1, BORDER)),
            padding=ft.Padding.symmetric(horizontal=18),
            content=ft.Row([
                ft.Column([
                    ft.Text(str(self.settings.BRANDING.get("gym_name", "Fitnex Gym")), size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ft.Text("Commercial Gym Management", size=11, color=TEXT_MUTED),
                ], spacing=1),
                ft.Row([
                    *top_actions,
                    status_badge("Active"),
                    ft.Column([
                        ft.Text(self.current_user.full_name, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                        ft.Text(self.current_user.role, size=11, color=TEXT_MUTED),
                    ], spacing=1),
                    ft.IconButton(
                        icon=ft.Icons.LOGOUT,
                        icon_color=TEXT_PRIMARY,
                        tooltip="Logout",
                        on_click=lambda _: self.on_logout(),
                    ),
                ], alignment=ft.MainAxisAlignment.END, spacing=8),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        )

        if "mini_pos" in permissions and isinstance(self.current_user, Manager):
            content.controls = [ManagerDashboard(self.page, self.current_user).build()]
        elif isinstance(self.current_user, Owner):
            content.controls = [OwnerDashboard(self.page, self.current_user).build()]
        elif isinstance(self.current_user, Trainer):
            content.controls = [TrainerDashboard(self.page, self.current_user).build()]
        elif isinstance(self.current_user, Member):
            content.controls = [MemberPortalView(self.page, self.current_user).build()]

        return ft.Container(
            expand=True,
            bgcolor=BACKGROUND,
            content=ft.Column([
                top_bar,
                ft.Row([rail, ft.Container(expand=True, padding=20, content=content)], expand=True, spacing=0),
            ], expand=True, spacing=0),
        )
