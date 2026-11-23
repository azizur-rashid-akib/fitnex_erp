"""Owner commercial dashboard with analytics, staff, audit, and settings views."""

from __future__ import annotations

import csv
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
from ui.theme import ACCENT, BORDER, ERROR, SUCCESS, SURFACE, TEXT_MUTED, TEXT_PRIMARY, WARNING, metric_card


class OwnerDashboard:
    """Owner-only dashboard composed of four clean sub-view tabs."""

    def __init__(self, page: ft.Page, owner: Owner) -> None:
        if not isinstance(owner, Owner):
            raise PermissionError("OwnerDashboard requires an Owner role")
        self.page = page
        self.owner = owner
        self.settings = Settings()
        self.db = DatabaseManager()

    def build(self) -> ft.Control:
        tabs = ft.Tabs(
            selected_index=0,
            expand=True,
            tabs=[
                ft.Tab(text="Financial Overview", content=ft.Container(expand=True, padding=8, content=self.financial_overview())),
                ft.Tab(text="Staff & Pricing", content=ft.Container(expand=True, padding=8, content=self.staff_and_pricing())),
                ft.Tab(text="Secret Audit Log", content=ft.Container(expand=True, padding=8, content=self.audit_view())),
                ft.Tab(text="White-Label & System", content=ft.Container(expand=True, padding=8, content=self.system_settings())),
            ],
        )
        return ft.Container(expand=True, content=tabs)

    def financial_overview(self) -> ft.Control:
        today = date.today()
        month_start = today.replace(day=1)
        with self.db.get_session() as session:
            today_total = sum((Decimal(str(row.amount)) for row in session.scalars(select(TransactionORM).where(TransactionORM.created_at >= datetime.combine(today, datetime.min.time()))) if row.tx_type in {"Admission", "Renewal", "POS_Cash", "Due_Payment"}), Decimal("0.00"))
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
            next_month = (month_date.replace(year=month_date.year + 1, month=1) if month_date.month == 12 else month_date.replace(month=month_date.month + 1))
            with self.db.get_session() as session:
                rows = list(session.scalars(select(TransactionORM).where(TransactionORM.created_at >= datetime.combine(month_date, datetime.min.time()), TransactionORM.created_at < datetime.combine(next_month, datetime.min.time()))))
            revenue = sum((Decimal(str(row.amount)) for row in rows if row.tx_type in {"Admission", "Renewal", "POS_Cash", "POS_Due", "Due_Payment"}), Decimal("0.00"))
            month_expense = sum((Decimal(str(row.amount)) for row in rows if row.tx_type == "Expense"), Decimal("0.00"))
            profit = revenue - month_expense
            position = 5 - index
            chart_labels.append(charts.ChartAxisLabel(value=position, label=month_date.strftime("%b")))
            chart_groups.append(charts.BarChartGroup(x=position, rods=[
                charts.BarChartRod(to_y=float(revenue), width=12, color=ACCENT, tooltip=f"Revenue: BDT {revenue:.2f}"),
                charts.BarChartRod(to_y=float(profit), width=12, color=SUCCESS, tooltip=f"Profit: BDT {profit:.2f}"),
            ]))

        chart = charts.BarChart(
            expand=True,
            height=260,
            interactive=True,
            groups=chart_groups,
            bottom_axis=charts.ChartAxis(labels=chart_labels, label_size=12),
        )

        expense_category = ft.Dropdown(label="Expense Category", value="Rent", options=[ft.dropdown.Option("Rent"), ft.dropdown.Option("Electricity"), ft.dropdown.Option("Equipment Maintenance")])
        expense_amount = ft.TextField(label="Amount (BDT)", keyboard_type=ft.KeyboardType.NUMBER)
        expense_note = ft.TextField(label="Notes", multiline=True, min_lines=2)
        expense_message = ft.Text("", color=TEXT_MUTED)

        def save_expense(_: ft.ControlEvent) -> None:
            try:
                amount = Decimal(expense_amount.value or "0")
                if amount <= 0:
                    raise ValueError("Expense amount must be positive")
                with self.db.get_session() as session:
                    session.add(TransactionORM(member_id=None, staff_id=self.owner.id, supplement_id=None, tx_type="Expense", amount=amount, payment_mode="Cash", notes=f"{expense_category.value}: {expense_note.value or ''}"))
                AuditLogger(self.db).log_action(self.owner.id, "GYM_EXPENSE", expense_category.value or "Expense", f"Recorded expense of BDT {amount:.2f}")
                expense_message.value = "Expense saved successfully"
                expense_message.color = SUCCESS
            except Exception as exc:
                expense_message.value = str(exc)
                expense_message.color = ERROR
            self.page.update()

        expense_dialog = ft.AlertDialog(
            title=ft.Text("Record Gym Expense"),
            content=ft.Container(width=420, content=ft.Column([expense_category, expense_amount, expense_note, expense_message], tight=True)),
            actions=[ft.TextButton("Cancel", on_click=lambda _: close_dialog()), ft.ElevatedButton("Save Expense", bgcolor=ACCENT, on_click=save_expense)],
        )

        def close_dialog() -> None:
            expense_dialog.open = False
            self.page.update()

        def open_expense(_: ft.ControlEvent) -> None:
            self.page.show_dialog(expense_dialog)

        return ft.Column([
            ft.Row([
                ft.Container(expand=True, content=metric_card("Today's Collection", f"BDT {today_total:,.2f}", "৳", SUCCESS)),
                ft.Container(expand=True, content=metric_card("Monthly Revenue", f"BDT {monthly_revenue:,.2f}", "↗", ACCENT)),
                ft.Container(expand=True, content=metric_card("Pending Dues", f"BDT {due_total:,.2f}", "!", ERROR)),
                ft.Container(expand=True, content=metric_card("Net Profit", f"BDT {net_profit:,.2f}", "◎", WARNING)),
            ], spacing=12),
            ft.Row([ft.Container(expand=True, content=ft.Column([ft.Text("6-Month Revenue vs Net Profit", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), chart])), ft.Container(width=190, bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=14, padding=14, content=ft.Column([ft.Text("Actions", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), ft.ElevatedButton("Record Expense", icon=ft.Icons.ADD_CARD, bgcolor=ACCENT, on_click=open_expense)], spacing=10))], spacing=12),
        ], spacing=14, scroll=ft.ScrollMode.ADAPTIVE)

    def staff_and_pricing(self) -> ft.Control:
        staff_table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text("Name")), ft.DataColumn(ft.Text("Username")), ft.DataColumn(ft.Text("Role")), ft.DataColumn(ft.Text("Salary/Commission")), ft.DataColumn(ft.Text("Status")), ft.DataColumn(ft.Text("Action"))],
            rows=[],
            expand=True,
        )

        def refresh_staff() -> None:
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
                    refresh_staff()
                    self.page.update()

                staff_table.rows.append(ft.DataRow(cells=[ft.DataCell(ft.Text(user.full_name)), ft.DataCell(ft.Text(user.username)), ft.DataCell(ft.Text(user.role)), ft.DataCell(ft.Text(f"BDT {Decimal(str(user.salary_or_commission)):,.2f}")), ft.DataCell(ft.Text("Active" if user.is_active else "Inactive", color=SUCCESS if user.is_active else ERROR)), ft.DataCell(ft.ElevatedButton("Deactivate", disabled=not user.is_active, on_click=deactivate))]))

        refresh_staff()

        username = ft.TextField(label="Username")
        password = ft.TextField(label="Password", password=True, can_reveal_password=True)
        full_name = ft.TextField(label="Full Name")
        role = ft.Dropdown(label="Role", value="Manager", options=[ft.dropdown.Option("Manager"), ft.dropdown.Option("Trainer")])
        salary = ft.TextField(label="Salary/Commission", value="0", keyboard_type=ft.KeyboardType.NUMBER)
        freeze_pin = ft.TextField(label="Manager Freeze PIN", password=True, max_length=4)
        add_message = ft.Text("", color=TEXT_MUTED)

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
                    session.add(UserORM(full_name=full_name.value.strip(), username=username.value.strip(), password_hash=bcrypt.hashpw(password.value.encode("utf-8"), bcrypt.gensalt()).decode("utf-8"), role=role.value, secret_pin_hash=pin_hash, salary_or_commission=Decimal(salary.value or "0"), is_active=True))
                AuditLogger(self.db).log_action(self.owner.id, "STAFF_ADD", role.value or "Staff", f"Added staff {full_name.value}")
                add_message.value = "Staff added successfully"; add_message.color = SUCCESS
                refresh_staff()
            except Exception as exc:
                add_message.value = str(exc); add_message.color = ERROR
            self.page.update()

        add_form = ft.Container(bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=14, padding=16, content=ft.Column([ft.Text("Add Staff", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), full_name, username, password, role, salary, freeze_pin, ft.ElevatedButton("Add Staff", bgcolor=ACCENT, on_click=add_staff), add_message], tight=True, scroll=ft.ScrollMode.ADAPTIVE))

        price_fields: dict[int, ft.TextField] = {}
        price_cards: list[ft.Control] = []
        for months in (1, 3, 6, 12):
            field = ft.TextField(label="BDT", value=str(self.settings.PACKAGE_PRICES.get(months, 0)), keyboard_type=ft.KeyboardType.NUMBER)
            price_fields[months] = field
            price_cards.append(ft.Container(expand=True, bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=12, padding=12, content=ft.Column([ft.Text(f"{months} Month{'s' if months != 1 else ''}", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), field])))

        def save_prices(_: ft.ControlEvent) -> None:
            try:
                for months, field in price_fields.items():
                    value = float(field.value or "0")
                    if value < 0:
                        raise ValueError("Package prices cannot be negative")
                    self.settings.PACKAGE_PRICES[months] = value
                self.settings.save()
                self.page.snack_bar = ft.SnackBar(ft.Text("Membership package prices saved"))
                self.page.open(self.page.snack_bar)
            except Exception as exc:
                self.page.snack_bar = ft.SnackBar(ft.Text(str(exc)))
                self.page.open(self.page.snack_bar)

        return ft.Row([ft.Column([ft.Container(expand=True, content=ft.Column([ft.Text("Managers & Trainers", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), staff_table], scroll=ft.ScrollMode.ADAPTIVE)), ft.Text("Membership Package Pricing", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), ft.Row(price_cards, spacing=10), ft.ElevatedButton("Save Package Pricing", bgcolor=ACCENT, on_click=save_prices)], expand=True, spacing=12), add_form], expand=True, spacing=12)

    def audit_view(self) -> ft.Control:
        search = ft.TextField(label="Search actor, action, target, or details", expand=True)
        staff_filter = ft.Dropdown(label="Staff Member", options=[ft.dropdown.Option("All")], value="All")
        action_filter = ft.Dropdown(label="Action Type", options=[ft.dropdown.Option("All")], value="All")
        table = ft.DataTable(columns=[ft.DataColumn(ft.Text("Timestamp")), ft.DataColumn(ft.Text("Staff Actor")), ft.DataColumn(ft.Text("Action Type")), ft.DataColumn(ft.Text("Target")), ft.DataColumn(ft.Text("Details"))], rows=[])

        def refresh_logs() -> None:
            staff_id = None
            if staff_filter.value and staff_filter.value != "All":
                staff_id = int(staff_filter.value.split(":", 1)[0])
            action_type = None if action_filter.value in (None, "All") else action_filter.value
            entries = AuditLogger(self.db).get_logs(staff_id=staff_id, action_type=action_type, search_text=search.value)
            table.rows.clear()
            with self.db.get_session() as session:
                users = {user.id: user.full_name for user in session.scalars(select(UserORM))}
            for entry in entries:
                table.rows.append(ft.DataRow(cells=[ft.DataCell(ft.Text(entry.timestamp.strftime("%Y-%m-%d %H:%M") if entry.timestamp else "")), ft.DataCell(ft.Text(users.get(entry.actor_user_id, str(entry.actor_user_id)))), ft.DataCell(ft.Text(entry.action_type)), ft.DataCell(ft.Text(entry.target_entity)), ft.DataCell(ft.Text(entry.details))]))
            self.page.update()

        with self.db.get_session() as session:
            users = list(session.scalars(select(UserORM)))
            actions = list(dict.fromkeys(session.scalars(select(AuditLogORM.action_type)).all()))
        staff_filter.options = [ft.dropdown.Option("All")] + [ft.dropdown.Option(str(user.id) + ":" + user.full_name) for user in users]
        action_filter.options = [ft.dropdown.Option("All")] + [ft.dropdown.Option(action) for action in actions]

        def export_csv(_: ft.ControlEvent) -> None:
            output = Path("assets/pdfs/audit_log.csv")
            output.parent.mkdir(parents=True, exist_ok=True)
            entries = AuditLogger(self.db).get_logs()
            with self.db.get_session() as session:
                users = {user.id: user.full_name for user in session.scalars(select(UserORM))}
            with output.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(["Timestamp", "Staff Actor", "Action Type", "Target Entity", "Details"])
                for entry in entries:
                    writer.writerow([entry.timestamp.isoformat(), users.get(entry.actor_user_id, ""), entry.action_type, entry.target_entity, entry.details])
            self.page.snack_bar = ft.SnackBar(ft.Text(f"Audit log exported to {output}")); self.page.open(self.page.snack_bar)

        refresh_logs()
        search.on_change = lambda _: refresh_logs()
        staff_filter.on_change = lambda _: refresh_logs()
        action_filter.on_change = lambda _: refresh_logs()
        return ft.Column([ft.Row([search, staff_filter, action_filter, ft.ElevatedButton("Export CSV", icon=ft.Icons.DOWNLOAD, bgcolor=ACCENT, on_click=export_csv)], spacing=8), ft.Container(expand=True, border=ft.Border.all(1, BORDER), border_radius=12, content=ft.Column([table], scroll=ft.ScrollMode.ADAPTIVE))], expand=True, spacing=12)

    def system_settings(self) -> ft.Control:
        gym_name = ft.TextField(label="Gym Name", value=str(self.settings.BRANDING.get("gym_name", "Fitnex Gym")))
        gym_address = ft.TextField(label="Address", value=str(self.settings.BRANDING.get("gym_address", "")), multiline=True)
        gym_phone = ft.TextField(label="Phone", value=str(self.settings.BRANDING.get("gym_phone", "")))
        logo_path = ft.TextField(label="Logo PNG Path", value=str(self.settings.BRANDING.get("logo_path", "")), read_only=True)
        settings_message = ft.Text("", color=TEXT_MUTED)

        def pick_logo(_: ft.FilePickerResultEvent) -> None:
            if _.files:
                source = Path(_.files[0].path or "")
                if source.suffix.lower() != ".png":
                    settings_message.value = "Please select a PNG logo"; settings_message.color = ERROR
                elif source.is_file():
                    destination = self.settings.ASSETS_DIR / "branding" / source.name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    import shutil
                    shutil.copy2(source, destination)
                    logo_path.value = str(destination)
                    settings_message.value = "Logo selected; save to apply"
                    settings_message.color = SUCCESS
                self.page.update()

        picker = ft.FilePicker(on_result=pick_logo)
        self.page.overlay.append(picker)

        def save_branding(_: ft.ControlEvent) -> None:
            self.settings.BRANDING.update({"gym_name": gym_name.value or "Fitnex Gym", "gym_address": gym_address.value or "", "gym_phone": gym_phone.value or "", "logo_path": logo_path.value or ""})
            self.settings.save()
            settings_message.value = "White-label settings saved"
            settings_message.color = SUCCESS
            self.page.update()

        backup_status = ft.Text("No backup run yet", color=TEXT_MUTED)

        def run_backup(_: ft.ControlEvent) -> None:
            try:
                snapshot = BackupService(self.db, self.settings).create_snapshot()
                backup_status.value = f"Last backup: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} — {snapshot.name} — {'Online' if BackupService(self.db, self.settings).is_online() else 'Offline'}"
                backup_status.color = SUCCESS
            except Exception as exc:
                backup_status.value = f"Backup failed: {exc}"; backup_status.color = ERROR
            self.page.update()

        return ft.Row([
            ft.Container(expand=True, bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=14, padding=18, content=ft.Column([ft.Text("White-Label Branding", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), gym_name, gym_address, gym_phone, logo_path, ft.Row([ft.ElevatedButton("Pick Logo PNG", icon=ft.Icons.UPLOAD_FILE, on_click=lambda _: picker.pick_files(allow_multiple=False, allowed_extensions=["png"])), ft.ElevatedButton("Save Branding", bgcolor=ACCENT, on_click=save_branding)]), settings_message], spacing=12)),
            ft.Container(expand=True, bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=14, padding=18, content=ft.Column([ft.Text("Database & Backup", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), ft.Text(f"Current Mode: {'SQLite Local' if self.settings.DB_MODE == 'sqlite' else 'XAMPP MySQL'}", color=TEXT_PRIMARY), ft.Text("Switch DB_MODE in config/app_config.json between sqlite and mysql. Restart Fitnex after changing database configuration.", color=TEXT_MUTED), ft.ElevatedButton("Run Hybrid Backup Now", icon=ft.Icons.BACKUP, bgcolor=SUCCESS, on_click=run_backup), backup_status], spacing=12)),
        ], expand=True, spacing=12)


__all__ = ["OwnerDashboard"]
