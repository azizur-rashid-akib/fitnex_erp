"""Member desktop portal for live status, weight, workout, and diet data."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import flet as ft
import flet_charts as charts
from sqlalchemy import select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import FitnessRecordORM, FreezeLogORM, MemberORM, UserORM
from models.person import Member
from services.pdf_engine import WorkoutDietPDF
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
    metric_card,
    show_snackbar,
    status_badge,
)


class MemberPortalView:
    """Desktop read-only portal for a logged-in Member role."""

    def __init__(self, page: ft.Page, member: Member) -> None:
        if not isinstance(member, Member):
            raise PermissionError("MemberPortalView requires a Member role")
        self.page = page
        self.member = member
        self.settings = Settings()
        self.db = DatabaseManager()

    def build(self) -> ft.Control:
        with self.db.get_session() as session:
            member = session.get(MemberORM, self.member.id)
            if member is None:
                return ft.Container(content=ft.Text("Member record not found", color=ERROR))
            records = list(session.scalars(select(FitnessRecordORM).where(FitnessRecordORM.member_id == member.id).order_by(FitnessRecordORM.recorded_at.asc())))
            freezes = list(session.scalars(select(FreezeLogORM).where(FreezeLogORM.member_id == member.id).order_by(FreezeLogORM.freeze_start.desc())))
            trainer = session.get(UserORM, member.assigned_trainer_id) if member.assigned_trainer_id else None

        days_remaining = (member.expiry_date - date.today()).days
        freeze_status = "No Active Freeze"
        if member.status == "Frozen":
            if freezes:
                freeze_status = f"{freezes[0].freeze_start.isoformat()} -> {freezes[0].new_expiry_date.isoformat()}"
            else:
                freeze_status = "Frozen"

        status_cards = ft.Row([
            ft.Container(expand=True, content=metric_card("Membership Status", member.status, "●", SUCCESS if member.status == "Active" else (WARNING if member.status == "Frozen" else ERROR))),
            ft.Container(expand=True, content=metric_card("Expiry & Time Left", f"{member.expiry_date.isoformat()} ({days_remaining} days)", "◷", ACCENT)),
            ft.Container(expand=True, content=metric_card("Freeze Status", freeze_status, "❄", WARNING)),
            ft.Container(expand=True, content=metric_card("Pending Due", f"BDT {Decimal(str(member.due_balance)):,.2f}", "!", ERROR)),
        ], spacing=10)

        points = [
            charts.LineChartDataPoint(
                x=index,
                y=float(record.weight_kg),
                tooltip=f"{record.recorded_at.strftime('%Y-%m')} - {float(record.weight_kg):.2f} kg",
            )
            for index, record in enumerate(records)
        ]
        if points:
            weight_series = charts.LineChartData(points=points, curved=True, color=ACCENT, stroke_width=3, point=True)
            chart_control: ft.Control = charts.LineChart(
                data_series=[weight_series],
                interactive=True,
                expand=True,
                height=260,
                tooltip=charts.LineChartTooltip(bgcolor=CANVAS),
                horizontal_grid_lines=charts.ChartGridLines(color=BORDER, width=1),
                left_axis=charts.ChartAxis(show_labels=True, label_size=40),
                bottom_axis=charts.ChartAxis(show_labels=False),
                bgcolor=SURFACE,
            )
        else:
            chart_control = ft.Container(
                height=180,
                alignment=ft.Alignment(0, 0),
                content=ft.Text("No weight history recorded yet.", color=TEXT_MUTED),
            )

        latest = records[-1] if records else None
        workout = latest.workout_plan if latest and latest.workout_plan else "No workout routine assigned yet."
        diet = latest.diet_chart if latest and latest.diet_chart else "No Bangladeshi diet chart assigned yet."

        def download_pdf(_: ft.ControlEvent) -> None:
            try:
                output = self.settings.ASSETS_DIR / "pdfs" / f"{member.member_code}_member_plan.pdf"
                WorkoutDietPDF(self.settings).generate(
                    {
                        "member_name": member.full_name,
                        "trainer_name": trainer.full_name if trainer else "Fitnex Trainer",
                        "plan_name": "Member Fitness Plan",
                        "workout": dict(line.split(": ", 1) for line in workout.split("\n") if ": " in line),
                        "diet": dict(line.split(": ", 1) for line in diet.split("\n") if ": " in line),
                    },
                    output,
                )
                show_snackbar(self.page, f"PDF downloaded: {output.name}", "success")
            except Exception as exc:
                show_snackbar(self.page, f"Failed to export PDF: {exc}", "error")

        workout_card = ft.Container(
            expand=True,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=14,
            padding=16,
            content=ft.Column([
                ft.Text("Workout Routine", size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ft.Text(workout, selectable=True, color=TEXT_MUTED),
            ], spacing=8, scroll=ft.ScrollMode.ADAPTIVE),
        )
        diet_card = ft.Container(
            expand=True,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            border_radius=14,
            padding=16,
            content=ft.Column([
                ft.Text("Deshi Diet Chart", size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ft.Text(diet, selectable=True, color=TEXT_MUTED),
                action_button("Download PDF", icon=ft.Icons.DOWNLOAD, bgcolor=ACCENT, on_click=download_pdf),
            ], spacing=8, scroll=ft.ScrollMode.ADAPTIVE),
        )

        return ft.Column([
            ft.Row([
                ft.Text(f"Welcome, {member.full_name}", size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                status_badge(member.status),
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Text(f"Member Code: {member.member_code} | Trainer: {trainer.full_name if trainer else 'Not Assigned'}", color=TEXT_MUTED),
            status_cards,
            ft.Container(
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                border_radius=14,
                padding=16,
                content=ft.Column([
                    ft.Text("Weight Progression", size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    chart_control,
                ], spacing=8),
            ),
            ft.Row([workout_card, diet_card], expand=True, spacing=12),
        ], expand=True, spacing=12, scroll=ft.ScrollMode.ADAPTIVE)


__all__ = ["MemberPortalView"]
