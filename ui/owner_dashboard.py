"""Owner commercial dashboard with analytics, staff, audit, and settings views."""

from __future__ import annotations

import csv
import shutil
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import bcrypt
import flet as ft
import flet_charts as charts
from sqlalchemy import select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import AuditLogORM, MemberORM, TransactionORM, UserORM
from models.person import Owner
from services.audit_logger import AuditLogger
from services.backup_service import BackupService
from ui.theme import (
    ACCENT,
    BORDER,
    CANVAS,
    ERROR,
    ERROR_SURFACE,
    ON_ERROR_SURFACE,
    SUCCESS,
    SURFACE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WARNING,
    action_button,
    metric_card,
    show_snackbar,
)


class OwnerDashboard:
    """Owner-only dashboard composed of four clean sub-view tabs."""

    def __init__(self, page: ft.Page, owner: Owner) -> None:
        if not isinstance(owner, Owner):
            raise PermissionError("OwnerDashboard requires an Owner role")
        self.page = page
        self.owner = owner
        self.settings = Settings()
        self.db = DatabaseManager()

    def build(self, initial_tab: int = 0) -> ft.Control:
        tab_index = max(0, min(3, initial_tab))
        tabs = ft.Tabs(
            selected_index=tab_index,
            length=4,
            expand=True,
            content=ft.Column([
                ft.TabBar(tabs=[
                    ft.Tab(label="Financial Overview"),
                    ft.Tab(label="Staff & Pricing"),
                    ft.Tab(label="Secret Audit Log"),
                    ft.Tab(label="White-Label & System"),
                ]),
                ft.TabBarView(expand=True, controls=[
                    ft.Container(expand=True, padding=8, content=self.financial_overview()),
                    ft.Container(expand=True, padding=8, content=self.staff_and_pricing()),
                    ft.Container(expand=True, padding=8, content=self.audit_view()),
                    ft.Container(expand=True, padding=8, content=self.system_settings()),
                ]),
            ], expand=True),
        )
        return ft.Container(expand=True, content=tabs)

    def financial_overview(self) -> ft.Control:
        overview_body = ft.Column(spacing=14, scroll=ft.ScrollMode.ADAPTIVE)

        def build_overview_controls() -> list[ft.Control]:
            today = date.today()
            month_start = today.replace(day=1)
            with self.db.get_session() as session:
                today_total = sum(
                    (
                        Decimal(str(row.amount))
                        for row in session.scalars(select(TransactionORM).where(TransactionORM.created_at >= datetime.combine(today, datetime.min.time())))
                        if row.tx_type in {"Admission", "Renewal", "POS_Cash", "Due_Payment"}
                    ),
                    Decimal("0.00"),
                )
                monthly_rows = list(session.scalars(select(TransactionORM).where(TransactionORM.created_at >= datetime.combine(month_start, datetime.min.time()))))
                monthly_revenue = sum((Decimal(str(row.amount)) for row in monthly_rows if row.tx_type in {"Admission", "Renewal", "POS_Cash", "POS_Due", "Due_Payment"}), Decimal("0.00"))
                expenses = sum((Decimal(str(row.amount)) for row in monthly_rows if row.tx_type == "Expense"), Decimal("0.00"))
                salaries = sum((Decimal(str(row.salary_or_commission)) for row in session.scalars(select(UserORM))), Decimal("0.00"))
                due_total = sum((Decimal(str(row.due_balance)) for row in session.scalars(select(MemberORM))), Decimal("0.00"))

            net_profit = monthly_revenue - expenses - salaries

            chart_groups: list[charts.BarChartGroup] = []
            chart_labels: list[charts.ChartAxisLabel] = []
            now = date.today()
            for index in range(5, -1, -1):
                month_date = (now.replace(day=1) - timedelta(days=30 * index)).replace(day=1)
                next_month = month_date.replace(year=month_date.year + 1, month=1) if month_date.month == 12 else month_date.replace(month=month_date.month + 1)
                with self.db.get_session() as session:
                    rows = list(session.scalars(select(TransactionORM).where(TransactionORM.created_at >= datetime.combine(month_date, datetime.min.time()), TransactionORM.created_at < datetime.combine(next_month, datetime.min.time()))))
                revenue = sum((Decimal(str(row.amount)) for row in rows if row.tx_type in {"Admission", "Renewal", "POS_Cash", "POS_Due", "Due_Payment"}), Decimal("0.00"))
                month_expense = sum((Decimal(str(row.amount)) for row in rows if row.tx_type == "Expense"), Decimal("0.00"))
                profit = revenue - month_expense
                position = 5 - index
                chart_labels.append(charts.ChartAxisLabel(value=position, label=ft.Text(month_date.strftime("%b"), color=TEXT_MUTED, size=11)))
                chart_groups.append(
                    charts.BarChartGroup(
                        x=position,
                        rods=[
                            charts.BarChartRod(to_y=float(revenue), width=14, color=ACCENT, tooltip=f"Revenue: BDT {revenue:,.2f}"),
                            charts.BarChartRod(to_y=float(profit), width=14, color=SUCCESS, tooltip=f"Profit: BDT {profit:,.2f}"),
                        ],
                    )
                )

            chart = charts.BarChart(
                expand=True,
                height=260,
                interactive=True,
                bgcolor=SURFACE,
                tooltip=charts.BarChartTooltip(bgcolor=CANVAS),
                horizontal_grid_lines=charts.ChartGridLines(color=BORDER, width=1),
                groups=chart_groups,
                left_axis=charts.ChartAxis(show_labels=True, label_size=46),
                bottom_axis=charts.ChartAxis(labels=chart_labels, label_size=24),
            )

            def open_expense(_: ft.ControlEvent) -> None:
                expense_category = ft.Dropdown(
                    label="Expense Category",
                    value="Rent",
                    options=[ft.dropdown.Option("Rent"), ft.dropdown.Option("Electricity"), ft.dropdown.Option("Equipment Maintenance")],
                )
                expense_amount = ft.TextField(label="Amount (BDT)", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY)
                expense_note = ft.TextField(label="Notes", multiline=True, min_lines=2, bgcolor=CANVAS, color=TEXT_PRIMARY)
                expense_message = ft.Text("", color=TEXT_MUTED)

                def close_dialog(_: ft.ControlEvent | None = None) -> None:
                    expense_dialog.open = False
                    self.page.update()

                def save_expense(_: ft.ControlEvent) -> None:
                    try:
                        amount = Decimal(expense_amount.value or "0")
                        if amount <= 0:
                            raise ValueError("Expense amount must be positive")
                        with self.db.get_session() as session:
                            session.add(
                                TransactionORM(
                                    member_id=None,
                                    staff_id=self.owner.id,
                                    supplement_id=None,
                                    tx_type="Expense",
                                    amount=amount,
                                    payment_mode="Cash",
                                    notes=f"{expense_category.value}: {expense_note.value or ''}",
                                )
                            )
                        AuditLogger(self.db).log_action(self.owner.id, "GYM_EXPENSE", expense_category.value or "Expense", f"Recorded expense of BDT {amount:.2f}")
                        expense_dialog.open = False
                        overview_body.controls = build_overview_controls()
                        show_snackbar(self.page, f"Expense of BDT {amount:,.2f} recorded", "success")
                        self.page.update()
                    except Exception as exc:
                        expense_message.value = str(exc)
                        expense_message.color = ERROR
                        self.page.update()

                expense_amount.on_submit = save_expense
                expense_dialog = ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Record Gym Expense", color=TEXT_PRIMARY),
                    content=ft.Container(width=420, content=ft.Column([expense_category, expense_amount, expense_note, expense_message], tight=True, spacing=10)),
                    actions=[
                        ft.TextButton("Cancel", on_click=close_dialog),
                        action_button("Save Expense", icon=ft.Icons.SAVE, bgcolor=ACCENT, on_click=save_expense),
                    ],
                )
                self.page.show_dialog(expense_dialog)

            legend = ft.Row([
                ft.Row([ft.Container(width=12, height=12, border_radius=3, bgcolor=ACCENT), ft.Text("Revenue", size=12, color=TEXT_MUTED)], spacing=6),
                ft.Row([ft.Container(width=12, height=12, border_radius=3, bgcolor=SUCCESS), ft.Text("Net Profit", size=12, color=TEXT_MUTED)], spacing=6),
            ], spacing=16)

            return [
                ft.Row([
                    ft.Container(expand=True, content=metric_card("Today's Collection", f"BDT {today_total:,.2f}", "৳", SUCCESS)),
                    ft.Container(expand=True, content=metric_card("Monthly Revenue", f"BDT {monthly_revenue:,.2f}", "↗", ACCENT)),
                    ft.Container(expand=True, content=metric_card("Pending Dues", f"BDT {due_total:,.2f}", "!", ERROR)),
                    ft.Container(expand=True, content=metric_card("Net Profit", f"BDT {net_profit:,.2f}", "◎", WARNING)),
                ], spacing=12),
                ft.Row([
                    ft.Container(
                        expand=True,
                        bgcolor=SURFACE,
                        border=ft.Border.all(1, BORDER),
                        border_radius=14,
                        padding=16,
                        content=ft.Column([
                            ft.Row([ft.Text("6-Month Revenue vs Net Profit", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), legend], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                            chart,
                        ], spacing=10),
                    ),
                    ft.Container(
                        width=210,
                        bgcolor=SURFACE,
                        border=ft.Border.all(1, BORDER),
                        border_radius=14,
                        padding=16,
                        content=ft.Column([
                            ft.Text("Quick Actions", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                            ft.Text("Log rent, utilities, or equipment expenses.", size=12, color=TEXT_MUTED),
                            action_button("Record Expense", icon=ft.Icons.ADD_CARD, bgcolor=ACCENT, on_click=open_expense),
                        ], spacing=10),
                    ),
                ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.START),
            ]

        overview_body.controls = build_overview_controls()
        return overview_body

    def staff_and_pricing(self) -> ft.Control:
        staff_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Name")),
                ft.DataColumn(ft.Text("Username")),
                ft.DataColumn(ft.Text("Role")),
                ft.DataColumn(ft.Text("Salary/Commission")),
                ft.DataColumn(ft.Text("Status")),
                ft.DataColumn(ft.Text("Action")),
            ],
            rows=[],
        )

        def refresh_staff(update_ui: bool = False) -> None:
            staff_table.rows.clear()
            with self.db.get_session() as session:
                users = list(session.scalars(select(UserORM).where(UserORM.role.in_(["Manager", "Trainer"]))))
            for user in users:
                def deactivate(_: ft.ControlEvent, user_id: int = user.id) -> None:
                    with self.db.get_session() as session:
                        target = session.get(UserORM, user_id)
                        if target:
                            target.is_active = False
                    AuditLogger(self.db).log_action(self.owner.id, "STAFF_DEACTIVATE", f"User:{user_id}", "Staff account deactivated")
                    refresh_staff(update_ui=True)
                    show_snackbar(self.page, "Staff account deactivated", "info")

                staff_table.rows.append(
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(user.full_name, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(user.username, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(user.role, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(f"BDT {Decimal(str(user.salary_or_commission)):,.2f}", color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text("Active" if user.is_active else "Inactive", weight=ft.FontWeight.BOLD, color=SUCCESS if user.is_active else ERROR)),
                        ft.DataCell(
                            action_button(
                                "Deactivate",
                                bgcolor=ERROR_SURFACE,
                                color=ON_ERROR_SURFACE,
                                disabled=not user.is_active,
                                on_click=deactivate,
                            )
                        ),
                    ])
                )
            if update_ui:
                self.page.update()

        refresh_staff(update_ui=False)

        username = ft.TextField(label="Username", bgcolor=CANVAS, color=TEXT_PRIMARY)
        password = ft.TextField(label="Password", password=True, can_reveal_password=True, bgcolor=CANVAS, color=TEXT_PRIMARY)
        full_name = ft.TextField(label="Full Name", bgcolor=CANVAS, color=TEXT_PRIMARY)
        role = ft.Dropdown(label="Role", value="Manager", options=[ft.dropdown.Option("Manager"), ft.dropdown.Option("Trainer")])
        salary = ft.TextField(label="Salary/Commission", value="0", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY)
        freeze_pin = ft.TextField(label="Manager Freeze PIN", password=True, can_reveal_password=True, max_length=4, bgcolor=CANVAS, color=TEXT_PRIMARY)
        add_message = ft.Text("", color=TEXT_MUTED)

        def on_role_change(_: ft.ControlEvent) -> None:
            is_manager = role.value == "Manager"
            freeze_pin.disabled = not is_manager
            if not is_manager:
                freeze_pin.value = ""
            self.page.update()

        role.on_select = on_role_change

        def add_staff(_: ft.ControlEvent) -> None:
            try:
                if not full_name.value or not username.value or not password.value:
                    raise ValueError("Name, username, and password are required")
                if role.value == "Manager" and (len(freeze_pin.value or "") != 4 or not (freeze_pin.value or "").isdigit()):
                    raise ValueError("Manager Freeze PIN must be 4 digits")
                with self.db.get_session() as session:
                    if session.scalar(select(UserORM).where(UserORM.username == username.value.strip())):
                        raise ValueError("Username already exists")
                    pin_hash = bcrypt.hashpw((freeze_pin.value or "").encode("utf-8"), bcrypt.gensalt()).decode("utf-8") if role.value == "Manager" else None
                    session.add(
                        UserORM(
                            full_name=full_name.value.strip(),
                            username=username.value.strip(),
                            password_hash=bcrypt.hashpw(password.value.encode("utf-8"), bcrypt.gensalt()).decode("utf-8"),
                            role=role.value,
                            secret_pin_hash=pin_hash,
                            salary_or_commission=Decimal(salary.value or "0"),
                            is_active=True,
                        )
                    )
                added_name = full_name.value.strip()
                AuditLogger(self.db).log_action(self.owner.id, "STAFF_ADD", role.value or "Staff", f"Added staff {added_name}")
                full_name.value = ""
                username.value = ""
                password.value = ""
                salary.value = "0"
                freeze_pin.value = ""
                add_message.value = f"Added {added_name} successfully"
                add_message.color = SUCCESS
                refresh_staff(update_ui=False)
                show_snackbar(self.page, f"Staff {added_name} added", "success")
            except Exception as exc:
                add_message.value = str(exc)
                add_message.color = ERROR
            self.page.update()

        add_form = ft.Container(
            width=320,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=14,
            padding=16,
            content=ft.Column([
                ft.Text("Add Staff", size=16, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                full_name,
                username,
                password,
                role,
                salary,
                freeze_pin,
                action_button("Add Staff", icon=ft.Icons.PERSON_ADD, bgcolor=ACCENT, on_click=add_staff),
                add_message,
            ], tight=True, scroll=ft.ScrollMode.ADAPTIVE, spacing=10),
        )

        price_fields: dict[int, ft.TextField] = {}
        price_cards: list[ft.Control] = []
        for months in (1, 3, 6, 12):
            field = ft.TextField(label="BDT", value=str(self.settings.PACKAGE_PRICES.get(months, 0)), keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY)
            price_fields[months] = field
            price_cards.append(
                ft.Container(
                    expand=True,
                    bgcolor=SURFACE,
                    border=ft.Border.all(1, BORDER),
                    border_radius=12,
                    padding=12,
                    content=ft.Column([ft.Text(f"{months} Month{'s' if months != 1 else ''}", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), field], spacing=6),
                )
            )

        def save_prices(_: ft.ControlEvent) -> None:
            try:
                for months, field in price_fields.items():
                    value = float(field.value or "0")
                    if value < 0:
                        raise ValueError("Package prices cannot be negative")
                    self.settings.PACKAGE_PRICES[months] = value
                self.settings.save()
                show_snackbar(self.page, "Membership package prices saved", "success")
            except Exception as exc:
                show_snackbar(self.page, str(exc), "error")

        return ft.Row([
            ft.Column([
                ft.Text("Managers & Trainers", size=16, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ft.Container(
                    expand=True,
                    border=ft.Border.all(1, BORDER),
                    border_radius=12,
                    padding=6,
                    content=ft.Column([ft.Row([staff_table], scroll=ft.ScrollMode.ADAPTIVE)], expand=True, scroll=ft.ScrollMode.ADAPTIVE),
                ),
                ft.Text("Membership Package Pricing", size=16, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ft.Row(price_cards, spacing=10),
                action_button("Save Package Pricing", icon=ft.Icons.SAVE, bgcolor=ACCENT, on_click=save_prices),
            ], expand=True, spacing=12),
            add_form,
        ], expand=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.START)

    def audit_view(self) -> ft.Control:
        search = ft.TextField(label="Search actor, action, target, or details", expand=True, bgcolor=CANVAS, color=TEXT_PRIMARY, prefix_icon=ft.Icons.SEARCH)
        staff_filter = ft.Dropdown(label="Staff Member", options=[ft.dropdown.Option("All")], value="All", width=220)
        action_filter = ft.Dropdown(label="Action Type", options=[ft.dropdown.Option("All")], value="All", width=220)
        table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Timestamp")),
                ft.DataColumn(ft.Text("Staff Actor")),
                ft.DataColumn(ft.Text("Action Type")),
                ft.DataColumn(ft.Text("Target")),
                ft.DataColumn(ft.Text("Details")),
            ],
            rows=[],
        )

        def refresh_logs(update_ui: bool = True) -> None:
            staff_id = None
            if staff_filter.value and staff_filter.value != "All":
                staff_id = int(staff_filter.value.split(":", 1)[0])
            action_type = None if action_filter.value in (None, "All") else action_filter.value
            entries = AuditLogger(self.db).get_logs(staff_id=staff_id, action_type=action_type, search_text=search.value)
            table.rows.clear()
            with self.db.get_session() as session:
                users = {user.id: user.full_name for user in session.scalars(select(UserORM))}
            for entry in entries:
                table.rows.append(
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(entry.timestamp.strftime("%Y-%m-%d %H:%M") if entry.timestamp else "", color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(users.get(entry.actor_user_id, str(entry.actor_user_id)), color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(entry.action_type, color=ACCENT, weight=ft.FontWeight.W_600)),
                        ft.DataCell(ft.Text(entry.target_entity, color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(entry.details, color=TEXT_MUTED)),
                    ])
                )
            if update_ui:
                self.page.update()

        with self.db.get_session() as session:
            users = list(session.scalars(select(UserORM)))
            actions = list(dict.fromkeys(session.scalars(select(AuditLogORM.action_type)).all()))
        staff_filter.options = [ft.dropdown.Option("All")] + [ft.dropdown.Option(str(user.id) + ":" + user.full_name) for user in users]
        action_filter.options = [ft.dropdown.Option("All")] + [ft.dropdown.Option(action) for action in actions]

        def export_csv(_: ft.ControlEvent) -> None:
            try:
                output = self.settings.ASSETS_DIR / "pdfs" / "audit_log.csv"
                output.parent.mkdir(parents=True, exist_ok=True)
                entries = AuditLogger(self.db).get_logs()
                with self.db.get_session() as session:
                    users = {user.id: user.full_name for user in session.scalars(select(UserORM))}
                with output.open("w", newline="", encoding="utf-8") as csv_file:
                    writer = csv.writer(csv_file)
                    writer.writerow(["Timestamp", "Staff Actor", "Action Type", "Target Entity", "Details"])
                    for entry in entries:
                        writer.writerow([entry.timestamp.isoformat(), users.get(entry.actor_user_id, ""), entry.action_type, entry.target_entity, entry.details])
                show_snackbar(self.page, f"Audit log exported to {output.name}", "success")
            except Exception as exc:
                show_snackbar(self.page, f"Export failed: {exc}", "error")

        refresh_logs(update_ui=False)
        search.on_change = lambda _: refresh_logs(update_ui=True)
        staff_filter.on_select = lambda _: refresh_logs(update_ui=True)
        action_filter.on_select = lambda _: refresh_logs(update_ui=True)
        return ft.Column([
            ft.Row([search, staff_filter, action_filter, action_button("Export CSV", icon=ft.Icons.DOWNLOAD, bgcolor=ACCENT, on_click=export_csv)], spacing=8),
            ft.Container(
                expand=True,
                border=ft.Border.all(1, BORDER),
                border_radius=12,
                padding=6,
                content=ft.Column([ft.Row([table], scroll=ft.ScrollMode.ADAPTIVE)], expand=True, scroll=ft.ScrollMode.ADAPTIVE),
            ),
        ], expand=True, spacing=12)

    def system_settings(self) -> ft.Control:
        gym_name = ft.TextField(label="Gym Name", value=str(self.settings.BRANDING.get("gym_name", "Fitnex Gym")), bgcolor=CANVAS, color=TEXT_PRIMARY)
        gym_address = ft.TextField(label="Address", value=str(self.settings.BRANDING.get("gym_address", "")), multiline=True, bgcolor=CANVAS, color=TEXT_PRIMARY)
        gym_phone = ft.TextField(label="Phone", value=str(self.settings.BRANDING.get("gym_phone", "")), bgcolor=CANVAS, color=TEXT_PRIMARY)
        logo_path = ft.TextField(label="Logo PNG Path", value=str(self.settings.BRANDING.get("logo_path", "")), read_only=True, bgcolor=CANVAS, color=TEXT_PRIMARY)
        settings_message = ft.Text("", color=TEXT_MUTED)

        picker = ft.FilePicker()

        async def pick_logo(_: ft.ControlEvent) -> None:
            files = await picker.pick_files(dialog_title="Select Gym Logo PNG", file_type=ft.FilePickerFileType.CUSTOM, allowed_extensions=["png"], allow_multiple=False)
            if files:
                source = Path(files[0].path or "")
                if source.suffix.lower() != ".png":
                    settings_message.value = "Please select a PNG logo"
                    settings_message.color = ERROR
                elif source.is_file():
                    destination = self.settings.ASSETS_DIR / "branding" / source.name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)
                    logo_path.value = str(destination)
                    settings_message.value = "Logo selected; save to apply"
                    settings_message.color = SUCCESS
                self.page.update()

        def save_branding(_: ft.ControlEvent) -> None:
            self.settings.BRANDING.update({
                "gym_name": gym_name.value or "Fitnex Gym",
                "gym_address": gym_address.value or "",
                "gym_phone": gym_phone.value or "",
                "logo_path": logo_path.value or "",
            })
            self.settings.save()
            settings_message.value = "White-label settings saved"
            settings_message.color = SUCCESS
            show_snackbar(self.page, "White-label settings saved", "success")
            self.page.update()

        backup_status = ft.Text("No backup run yet", color=TEXT_MUTED)

        def run_backup(_: ft.ControlEvent) -> None:
            try:
                service = BackupService(self.db, self.settings)
                snapshot = service.create_snapshot()
                backup_status.value = f"Last backup: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} — {snapshot.name} — {'Online' if service.is_online() else 'Offline'}"
                backup_status.color = SUCCESS
                show_snackbar(self.page, f"Backup complete: {snapshot.name}", "success")
            except Exception as exc:
                backup_status.value = f"Backup failed: {exc}"
                backup_status.color = ERROR
                show_snackbar(self.page, f"Backup failed: {exc}", "error")
            self.page.update()

        return ft.Row([
            ft.Container(
                expand=True,
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                border_radius=14,
                padding=18,
                content=ft.Column([
                    ft.Text("White-Label Branding", size=16, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    gym_name,
                    gym_address,
                    gym_phone,
                    logo_path,
                    ft.Row([
                        action_button("Pick Logo PNG", icon=ft.Icons.UPLOAD_FILE, bgcolor=BORDER, on_click=pick_logo),
                        action_button("Save Branding", icon=ft.Icons.SAVE, bgcolor=ACCENT, on_click=save_branding),
                    ], spacing=10),
                    settings_message,
                ], spacing=12),
            ),
            ft.Container(
                expand=True,
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                border_radius=14,
                padding=18,
                content=ft.Column([
                    ft.Text("Database & Backup", size=16, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ft.Text(f"Current Mode: {'SQLite Local' if self.settings.DB_MODE == 'sqlite' else 'XAMPP MySQL'}", color=TEXT_PRIMARY),
                    ft.Text("Switch DB_MODE in config/app_config.json between sqlite and mysql. Restart Fitnex after changing database configuration.", color=TEXT_MUTED),
                    action_button("Run Hybrid Backup Now", icon=ft.Icons.BACKUP, bgcolor=SUCCESS, on_click=run_backup),
                    backup_status,
                ], spacing=12),
            ),
        ], expand=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.START)


__all__ = ["OwnerDashboard"]
