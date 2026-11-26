"""Trainer assigned-member fitness, BMI, workout, and diet dashboard."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import flet as ft
from sqlalchemy import select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import FitnessRecordORM, MemberORM
from models.member_service import MemberService
from models.person import Trainer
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
    show_snackbar,
)


class TrainerDashboard:
    """Manage assigned members and save monthly fitness records."""

    TEMPLATES: dict[str, tuple[str, str]] = {
        "Fat Loss - Deshi Diet": (
            "Sat: Full-body A\nSun: 35-min walk + mobility\nMon: Full-body B\nTue: Cardio\nWed: Full-body C\nThu: Mobility\nFri: Rest",
            "Breakfast: oats/chira, banana, 2 boiled eggs\nMid-morning: banana or seasonal fruit\nLunch: 1 cup white/brown rice, dal, rui/tilapia/pangas fish, vegetables\nAfternoon: chira or tea\nDinner: chicken breast or fish, dal, salad",
        ),
        "Lean Muscle Bulk - Deshi Diet": (
            "Sat: Push - bench, overhead press, triceps\nSun: Pull - rows, pulldowns, curls\nMon: Legs - squat, lunge, calf raise\nTue: Rest\nWed: Push - incline, lateral raise\nThu: Pull - deadlift, row\nFri: Legs",
            "Breakfast: oats, banana, 3 eggs, milk\nMid-morning: chira and nuts\nLunch: rice, dal, chicken breast/fish, vegetables\nAfternoon: banana and yogurt\nDinner: rice/roti, dal, chicken or fish, salad",
        ),
        "Beginner 3-Day Split": (
            "Sat: Full body - squat, push-up, row\nSun: Rest\nMon: Full body - lunge, press, pulldown\nTue: Rest\nWed: Full body - hinge, carry, core\nThu: Walking\nFri: Rest",
            "Breakfast: oats/chira, banana, 2 boiled eggs\nLunch: rice/dal, vegetables, fish/chicken\nAfternoon: seasonal fruit\nDinner: roti/rice, dal, grilled fish or chicken",
        ),
        "Push/Pull/Legs": (
            "Sat: Push - chest, shoulders, triceps\nSun: Pull - back, rear delts, biceps\nMon: Legs - squat, Romanian deadlift, calves\nTue: Rest\nWed: Push - shoulders, chest\nThu: Pull - rows, pulldowns\nFri: Legs",
            "Breakfast: oats, banana, eggs\nLunch: rice, dal, chicken breast/pangas/tilapia/rui fish, vegetables\nAfternoon: chira or yogurt\nDinner: roti/rice, dal, lean protein, salad",
        ),
    }

    def __init__(self, page: ft.Page, trainer: Trainer) -> None:
        if not isinstance(trainer, Trainer):
            raise PermissionError("TrainerDashboard requires a Trainer role")
        self.page = page
        self.trainer = trainer
        self.settings = Settings()
        self.db = DatabaseManager()
        self.selected_member_id: int | None = None

    def build(self, initial_tab: int = 0) -> ft.Control:
        default_tab = max(0, min(1, initial_tab))
        search = ft.TextField(label="Search assigned members", prefix_icon=ft.Icons.SEARCH, bgcolor=CANVAS, color=TEXT_PRIMARY)
        member_list = ft.Column(expand=True, scroll=ft.ScrollMode.ADAPTIVE, spacing=6)
        detail = ft.Column(expand=True, spacing=10)

        def load_detail(member_id: int, tab_index: int = default_tab, update_ui: bool = True) -> None:
            self.selected_member_id = member_id
            with self.db.get_session() as session:
                member = session.get(MemberORM, member_id)
                records = list(session.scalars(select(FitnessRecordORM).where(FitnessRecordORM.member_id == member_id).order_by(FitnessRecordORM.recorded_at.desc())))
            if member is None:
                return

            latest = records[0] if records else None
            weight = ft.TextField(label="Weight (kg)", value=str(latest.weight_kg if latest else "70"), keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY, expand=True)
            height = ft.TextField(label="Height (cm)", value=str(latest.height_cm if latest else "170"), keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY, expand=True)
            chest = ft.TextField(label="Chest (in)", value=str(latest.chest_in or "") if latest else "", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY, expand=True)
            waist = ft.TextField(label="Waist (in)", value=str(latest.waist_in or "") if latest else "", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY, expand=True)
            arms = ft.TextField(label="Arms (in)", value=str(latest.arms_in or "") if latest else "", keyboard_type=ft.KeyboardType.NUMBER, bgcolor=CANVAS, color=TEXT_PRIMARY, expand=True)
            bmi_text = ft.Text("BMI: -", size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)

            def bmi_category(bmi: Decimal) -> tuple[str, str]:
                if bmi < 18.5:
                    return "Underweight", ACCENT
                if bmi < 25:
                    return "Normal", SUCCESS
                if bmi < 30:
                    return "Overweight", WARNING
                return "Obese", ERROR

            def update_bmi(_: ft.ControlEvent | None = None, push_update: bool = True) -> None:
                try:
                    bmi = MemberService.calculate_bmi(weight.value or "0", height.value or "0")
                    category, color = bmi_category(bmi)
                    bmi_text.value = f"BMI: {bmi:.2f} — {category}"
                    bmi_text.color = color
                except Exception:
                    bmi_text.value = "BMI: Invalid values"
                    bmi_text.color = ERROR
                if push_update:
                    self.page.update()

            weight.on_change = lambda e: update_bmi(e, push_update=True)
            height.on_change = lambda e: update_bmi(e, push_update=True)
            update_bmi(push_update=False)

            history = ft.DataTable(
                columns=[ft.DataColumn(ft.Text("Date")), ft.DataColumn(ft.Text("Weight")), ft.DataColumn(ft.Text("Height")), ft.DataColumn(ft.Text("BMI"))],
                rows=[
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(record.recorded_at.strftime("%Y-%m-%d"), color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(record.weight_kg), color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(record.height_cm), color=TEXT_PRIMARY)),
                        ft.DataCell(ft.Text(str(record.bmi), color=TEXT_PRIMARY)),
                    ])
                    for record in records
                ],
            )

            metrics_message = ft.Text("", color=TEXT_MUTED)
            plan_message = ft.Text("", color=TEXT_MUTED)

            def save_metrics(_: ft.ControlEvent) -> None:
                try:
                    bmi = MemberService.calculate_bmi(weight.value or "0", height.value or "0")
                    with self.db.get_session() as session:
                        session.add(
                            FitnessRecordORM(
                                member_id=member_id,
                                trainer_id=self.trainer.id,
                                weight_kg=Decimal(weight.value or "0"),
                                height_cm=Decimal(height.value or "0"),
                                bmi=bmi,
                                chest_in=Decimal(chest.value) if chest.value else None,
                                waist_in=Decimal(waist.value) if waist.value else None,
                                arms_in=Decimal(arms.value) if arms.value else None,
                                workout_plan=latest.workout_plan if latest else "",
                                diet_chart=latest.diet_chart if latest else "",
                                recorded_at=datetime.now(),
                            )
                        )
                    load_detail(member_id, tab_index=0, update_ui=False)
                    show_snackbar(self.page, "Body metrics saved", "success")
                    self.page.update()
                except Exception as exc:
                    metrics_message.value = str(exc)
                    metrics_message.color = ERROR
                    self.page.update()

            workout_text = ft.TextField(label="Workout Routine", value=latest.workout_plan if latest else "", multiline=True, min_lines=8, expand=True, bgcolor=CANVAS, color=TEXT_PRIMARY)
            diet_text = ft.TextField(label="Bangladeshi Diet Chart", value=latest.diet_chart if latest else "", multiline=True, min_lines=8, expand=True, bgcolor=CANVAS, color=TEXT_PRIMARY)
            template = ft.Dropdown(label="Ready-made Template", options=[ft.dropdown.Option(name) for name in self.TEMPLATES])

            def choose_template(_: ft.ControlEvent) -> None:
                selected = template.value
                if selected in self.TEMPLATES:
                    workout_text.value, diet_text.value = self.TEMPLATES[selected]
                    self.page.update()

            template.on_select = choose_template

            def save_plan(_: ft.ControlEvent) -> None:
                try:
                    weight_value = Decimal(weight.value or "70")
                    height_value = Decimal(height.value or "170")
                    bmi = MemberService.calculate_bmi(weight_value, height_value)
                    with self.db.get_session() as session:
                        session.add(
                            FitnessRecordORM(
                                member_id=member_id,
                                trainer_id=self.trainer.id,
                                weight_kg=weight_value,
                                height_cm=height_value,
                                bmi=bmi,
                                chest_in=Decimal(chest.value) if chest.value else None,
                                waist_in=Decimal(waist.value) if waist.value else None,
                                arms_in=Decimal(arms.value) if arms.value else None,
                                workout_plan=workout_text.value or "",
                                diet_chart=diet_text.value or "",
                                recorded_at=datetime.now(),
                            )
                        )
                    load_detail(member_id, tab_index=1, update_ui=False)
                    show_snackbar(self.page, "Workout and diet plan saved", "success")
                    self.page.update()
                except Exception as exc:
                    plan_message.value = str(exc)
                    plan_message.color = ERROR
                    self.page.update()

            def export_plan(_: ft.ControlEvent) -> None:
                try:
                    output = self.settings.ASSETS_DIR / "pdfs" / f"{member.member_code}_workout_diet.pdf"
                    WorkoutDietPDF(self.settings).generate(
                        {
                            "member_name": member.full_name,
                            "trainer_name": self.trainer.full_name,
                            "plan_name": template.value or "Custom Plan",
                            "workout": dict(day_line.split(": ", 1) for day_line in (workout_text.value or "").split("\n") if ": " in day_line),
                            "diet": dict(diet_line.split(": ", 1) for diet_line in (diet_text.value or "").split("\n") if ": " in diet_line),
                        },
                        output,
                    )
                    plan_message.value = f"PDF exported: {output.name}"
                    plan_message.color = SUCCESS
                    show_snackbar(self.page, f"PDF exported: {output.name}", "success")
                except Exception as exc:
                    plan_message.value = str(exc)
                    plan_message.color = ERROR
                self.page.update()

            tabs = ft.Tabs(
                expand=True,
                selected_index=tab_index,
                length=2,
                content=ft.Column([
                    ft.TabBar(tabs=[
                        ft.Tab(label="Monthly Body Metrics & BMI"),
                        ft.Tab(label="Workout & Deshi Diet Builder"),
                    ]),
                    ft.TabBarView(expand=True, controls=[
                        ft.Container(
                            padding=12,
                            content=ft.Column([
                                ft.Row([weight, height, chest, waist, arms], spacing=8),
                                bmi_text,
                                action_button("Save Body Metrics", icon=ft.Icons.SAVE, bgcolor=ACCENT, on_click=save_metrics),
                                metrics_message,
                                ft.Text("History", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                                ft.Container(
                                    border=ft.Border.all(1, BORDER),
                                    border_radius=10,
                                    padding=6,
                                    content=ft.Row([history], scroll=ft.ScrollMode.ADAPTIVE),
                                ),
                            ], spacing=10, scroll=ft.ScrollMode.ADAPTIVE),
                        ),
                        ft.Container(
                            padding=12,
                            content=ft.Column([
                                template,
                                ft.Row([workout_text, diet_text], expand=True, spacing=10),
                                ft.Row([
                                    action_button("Save Plan", icon=ft.Icons.SAVE, bgcolor=ACCENT, on_click=save_plan),
                                    action_button("Export Routine & Diet PDF", icon=ft.Icons.PICTURE_AS_PDF, bgcolor=SUCCESS, on_click=export_plan),
                                ], spacing=8),
                                plan_message,
                            ], spacing=10, scroll=ft.ScrollMode.ADAPTIVE),
                        ),
                    ]),
                ], expand=True),
            )
            detail.controls = [ft.Text(f"{member.full_name} ({member.member_code})", size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), tabs]
            refresh_members(update_ui=False)
            if update_ui:
                self.page.update()

        def refresh_members(_: ft.ControlEvent | None = None, update_ui: bool = True) -> list[MemberORM]:
            needle = (search.value or "").strip().lower()
            with self.db.get_session() as session:
                members = list(session.scalars(select(MemberORM).where(MemberORM.assigned_trainer_id == self.trainer.id).order_by(MemberORM.full_name)))
            member_list.controls.clear()
            visible_members: list[MemberORM] = []
            for member in members:
                if needle and needle not in f"{member.full_name} {member.member_code} {member.phone}".lower():
                    continue
                visible_members.append(member)
                member_list.controls.append(
                    ft.ListTile(
                        selected=member.id == self.selected_member_id,
                        title=ft.Text(member.full_name, color=TEXT_PRIMARY, weight=ft.FontWeight.W_600),
                        subtitle=ft.Text(member.member_code, color=TEXT_MUTED),
                        on_click=lambda _, member_id=member.id: load_detail(member_id, tab_index=default_tab, update_ui=True),
                    )
                )
            if not visible_members:
                member_list.controls.append(ft.Container(padding=12, content=ft.Text("No matching members assigned.", color=TEXT_MUTED)))
            if update_ui:
                self.page.update()
            return visible_members

        search.on_change = lambda e: refresh_members(e, update_ui=True)
        initial_members = refresh_members(update_ui=False)
        if initial_members:
            load_detail(initial_members[0].id, tab_index=default_tab, update_ui=False)
        else:
            detail.controls = [
                ft.Container(
                    expand=True,
                    bgcolor=SURFACE,
                    border=ft.Border.all(1, BORDER),
                    border_radius=14,
                    alignment=ft.Alignment(0, 0),
                    padding=24,
                    content=ft.Column([
                        ft.Icon(ft.Icons.SUPERVISOR_ACCOUNT, size=48, color=ACCENT),
                        ft.Text("No Assigned Members Yet", size=20, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                        ft.Text("Members assigned to you will appear in the sidebar.", color=TEXT_MUTED),
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8, tight=True),
                )
            ]

        return ft.Row([
            ft.Container(
                width=280,
                bgcolor=SURFACE,
                border=ft.Border.all(1, BORDER),
                border_radius=12,
                padding=10,
                content=ft.Column([ft.Text("Assigned Members", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), search, member_list], spacing=8, expand=True),
            ),
            ft.Container(expand=True, content=detail),
        ], expand=True, spacing=12)


__all__ = ["TrainerDashboard"]
