"""Trainer assigned-member fitness, BMI, workout, and diet dashboard."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import flet as ft
from sqlalchemy import select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import FitnessRecordORM, MemberORM
from models.member_service import MemberService
from models.person import Trainer
from services.pdf_engine import WorkoutDietPDF
from ui.theme import ACCENT, BORDER, ERROR, SUCCESS, SURFACE, TEXT_MUTED, TEXT_PRIMARY, WARNING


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

    def build(self) -> ft.Control:
        search = ft.TextField(label="Search assigned members", expand=True, prefix_icon=ft.Icons.SEARCH)
        member_list = ft.Column(expand=True, scroll=ft.ScrollMode.ADAPTIVE, spacing=6)
        detail = ft.Column(expand=True, spacing=10)

        def load_detail(member_id: int) -> None:
            self.selected_member_id = member_id
            with self.db.get_session() as session:
                member = session.get(MemberORM, member_id)
                records = list(session.scalars(select(FitnessRecordORM).where(FitnessRecordORM.member_id == member_id).order_by(FitnessRecordORM.recorded_at.desc())))
            if member is None:
                return

            latest = records[0] if records else None
            weight = ft.TextField(label="Weight (kg)", value=str(latest.weight_kg if latest else "70"), keyboard_type=ft.KeyboardType.NUMBER)
            height = ft.TextField(label="Height (cm)", value=str(latest.height_cm if latest else "170"), keyboard_type=ft.KeyboardType.NUMBER)
            chest = ft.TextField(label="Chest (in)", value=str(latest.chest_in or "") if latest else "", keyboard_type=ft.KeyboardType.NUMBER)
            waist = ft.TextField(label="Waist (in)", value=str(latest.waist_in or "") if latest else "", keyboard_type=ft.KeyboardType.NUMBER)
            arms = ft.TextField(label="Arms (in)", value=str(latest.arms_in or "") if latest else "", keyboard_type=ft.KeyboardType.NUMBER)
            bmi_text = ft.Text("BMI: -", size=18, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)

            def bmi_category(bmi: Decimal) -> tuple[str, str]:
                if bmi < 18.5:
                    return "Underweight", ACCENT
                if bmi < 25:
                    return "Normal", SUCCESS
                if bmi < 30:
                    return "Overweight", WARNING
                return "Obese", ERROR

            def update_bmi(_: ft.ControlEvent | None = None) -> None:
                try:
                    bmi = MemberService.calculate_bmi(weight.value or "0", height.value or "0")
                    category, color = bmi_category(bmi)
                    bmi_text.value = f"BMI: {bmi:.2f} — {category}"; bmi_text.color = color
                except Exception:
                    bmi_text.value = "BMI: Invalid values"; bmi_text.color = ERROR
                self.page.update()

            weight.on_change = update_bmi
            height.on_change = update_bmi
            update_bmi()

            history = ft.DataTable(columns=[ft.DataColumn(ft.Text("Date")), ft.DataColumn(ft.Text("Weight")), ft.DataColumn(ft.Text("Height")), ft.DataColumn(ft.Text("BMI"))], rows=[ft.DataRow(cells=[ft.DataCell(ft.Text(record.recorded_at.strftime("%Y-%m-%d"))), ft.DataCell(ft.Text(str(record.weight_kg))), ft.DataCell(ft.Text(str(record.height_cm))), ft.DataCell(ft.Text(str(record.bmi)))]) for record in records])

            save_message = ft.Text("", color=TEXT_MUTED)

            def save_metrics(_: ft.ControlEvent) -> None:
                try:
                    bmi = MemberService.calculate_bmi(weight.value or "0", height.value or "0")
                    with self.db.get_session() as session:
                        session.add(FitnessRecordORM(member_id=member_id, trainer_id=self.trainer.id, weight_kg=Decimal(weight.value or "0"), height_cm=Decimal(height.value or "0"), bmi=bmi, chest_in=Decimal(chest.value) if chest.value else None, waist_in=Decimal(waist.value) if waist.value else None, arms_in=Decimal(arms.value) if arms.value else None, workout_plan=latest.workout_plan if latest else "", diet_chart=latest.diet_chart if latest else "", recorded_at=datetime.now()))
                    save_message.value = "Body metrics saved"; save_message.color = SUCCESS
                    load_detail(member_id)
                    self.page.update()
                except Exception as exc:
                    save_message.value = str(exc); save_message.color = ERROR
                    self.page.update()

            workout_text = ft.TextField(label="Workout Routine", value=latest.workout_plan if latest else "", multiline=True, min_lines=8, expand=True)
            diet_text = ft.TextField(label="Bangladeshi Diet Chart", value=latest.diet_chart if latest else "", multiline=True, min_lines=8, expand=True)
            template = ft.Dropdown(label="Ready-made Template", options=[ft.dropdown.Option(name) for name in self.TEMPLATES])

            def choose_template(_: ft.ControlEvent) -> None:
                selected = template.value
                if selected in self.TEMPLATES:
                    workout_text.value, diet_text.value = self.TEMPLATES[selected]
                    self.page.update()

            template.on_change = choose_template

            def save_plan(_: ft.ControlEvent) -> None:
                try:
                    weight_value = Decimal(weight.value or "70")
                    height_value = Decimal(height.value or "170")
                    bmi = MemberService.calculate_bmi(weight_value, height_value)
                    with self.db.get_session() as session:
                        session.add(FitnessRecordORM(member_id=member_id, trainer_id=self.trainer.id, weight_kg=weight_value, height_cm=height_value, bmi=bmi, chest_in=Decimal(chest.value) if chest.value else None, waist_in=Decimal(waist.value) if waist.value else None, arms_in=Decimal(arms.value) if arms.value else None, workout_plan=workout_text.value or "", diet_chart=diet_text.value or "", recorded_at=datetime.now()))
                    save_message.value = "Workout and diet plan saved"; save_message.color = SUCCESS
                    self.page.update()
                except Exception as exc:
                    save_message.value = str(exc); save_message.color = ERROR
                    self.page.update()

            def export_plan(_: ft.ControlEvent) -> None:
                output = self.settings.ASSETS_DIR / "pdfs" / f"{member.member_code}_workout_diet.pdf"
                WorkoutDietPDF(self.settings).generate({"member_name": member.full_name, "trainer_name": self.trainer.full_name, "plan_name": template.value or "Custom Plan", "workout": dict(day_line.split(": ", 1) for day_line in (workout_text.value or "").split("\n") if ": " in day_line), "diet": dict(diet_line.split(": ", 1) for diet_line in (diet_text.value or "").split("\n") if ": " in diet_line)}, output)
                save_message.value = f"PDF exported: {output.name}"; save_message.color = SUCCESS
                self.page.update()

            tabs = ft.Tabs(expand=True, selected_index=0, tabs=[
                ft.Tab(text="Monthly Body Metrics & BMI", content=ft.Container(padding=12, content=ft.Column([
                    ft.Row([weight, height, chest, waist, arms], spacing=8), bmi_text,
                    ft.ElevatedButton("Save Body Metrics", icon=ft.Icons.SAVE, bgcolor=ACCENT, on_click=save_metrics), save_message,
                    ft.Text("History", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), ft.Container(content=ft.Column([history], scroll=ft.ScrollMode.ADAPTIVE)),
                ], spacing=10, scroll=ft.ScrollMode.ADAPTIVE))),
                ft.Tab(text="Workout & Deshi Diet Builder", content=ft.Container(padding=12, content=ft.Column([
                    template,
                    ft.Row([workout_text, diet_text], expand=True, spacing=10),
                    ft.Row([ft.ElevatedButton("Save Plan", icon=ft.Icons.SAVE, bgcolor=ACCENT, on_click=save_plan), ft.ElevatedButton("Export Routine & Diet PDF", icon=ft.Icons.PICTURE_AS_PDF, bgcolor=SUCCESS, on_click=export_plan)], spacing=8),
                    save_message,
                ], spacing=10, scroll=ft.ScrollMode.ADAPTIVE))),
            ])
            detail.controls = [ft.Text(member.full_name, size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), tabs]
            self.page.update()

        def refresh_members(_: ft.ControlEvent | None = None) -> None:
            needle = (search.value or "").strip().lower()
            with self.db.get_session() as session:
                members = list(session.scalars(select(MemberORM).where(MemberORM.assigned_trainer_id == self.trainer.id).order_by(MemberORM.full_name)))
            member_list.controls.clear()
            for member in members:
                if needle and needle not in f"{member.full_name} {member.member_code} {member.phone}".lower():
                    continue
                member_list.controls.append(ft.ListTile(title=ft.Text(member.full_name, color=TEXT_PRIMARY), subtitle=ft.Text(member.member_code, color=TEXT_MUTED), on_click=lambda _, member_id=member.id: load_detail(member_id)))
            self.page.update()

        search.on_change = refresh_members
        refresh_members()
        return ft.Row([ft.Container(width=280, bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=12, padding=10, content=ft.Column([ft.Text("Assigned Members", weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), search, member_list], spacing=8)), ft.Container(expand=True, content=detail)], expand=True, spacing=12)


__all__ = ["TrainerDashboard"]
