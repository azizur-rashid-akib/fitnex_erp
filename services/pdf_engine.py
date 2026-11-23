"""Polymorphic white-labeled PDF exporters for Fitnex ERP."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.settings import Settings


class PDFExporter(ABC):
    """Abstract white-label PDF contract shared by all Fitnex documents."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.branding = self.settings.BRANDING

    @abstractmethod
    def generate(self, data: dict[str, Any], output_path: Path) -> Path:
        """Generate and return a branded PDF at the requested path."""
        raise NotImplementedError

    def _prepare_output(self, output_path: Path) -> Path:
        """Ensure a PDF destination directory exists and normalize its suffix."""
        destination = Path(output_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
        return destination

    def _header_lines(self) -> tuple[str, str, str]:
        """Return gym name, address, and phone branding values."""
        return (
            str(self.branding.get("gym_name", "Fitnex Gym")),
            str(self.branding.get("gym_address", "")),
            str(self.branding.get("gym_phone", "")),
        )


class MemberCardPDF(PDFExporter):
    """Generate a CR80-sized branded member ID card PDF."""

    def generate(self, data: dict[str, Any], output_path: Path) -> Path:
        destination = self._prepare_output(output_path)
        card_width, card_height = 85.60 * mm, 53.98 * mm
        pdf = canvas.Canvas(str(destination), pagesize=(card_width, card_height))
        gym_name, gym_address, gym_phone = self._header_lines()

        pdf.setFillColor(colors.HexColor("#0F172A"))
        pdf.rect(0, 0, card_width, card_height, fill=1, stroke=0)
        pdf.setFillColor(colors.HexColor("#06B6D4"))
        pdf.rect(0, card_height - 13 * mm, card_width, 13 * mm, fill=1, stroke=0)

        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawCentredString(card_width / 2, card_height - 8 * mm, gym_name)

        photo_path = Path(str(data.get("photo_path", "")))
        photo_x, photo_y = 4 * mm, 14 * mm
        photo_w, photo_h = 20 * mm, 23 * mm
        if photo_path.is_file():
            try:
                pdf.drawImage(str(photo_path), photo_x, photo_y, photo_w, photo_h, preserveAspectRatio=True, mask="auto")
            except Exception:
                pdf.setFillColor(colors.HexColor("#334155")); pdf.rect(photo_x, photo_y, photo_w, photo_h, fill=1, stroke=0)
        else:
            pdf.setFillColor(colors.HexColor("#334155"))
            pdf.rect(photo_x, photo_y, photo_w, photo_h, fill=1, stroke=0)
            pdf.setFillColor(colors.white)
            pdf.setFont("Helvetica-Bold", 8)
            pdf.drawCentredString(photo_x + photo_w / 2, photo_y + photo_h / 2, "MEMBER")

        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(28 * mm, 31 * mm, str(data.get("member_name", "Member")))
        pdf.setFont("Helvetica", 8)
        pdf.drawString(28 * mm, 26 * mm, f"ID: {data.get('member_code', '')}")
        pdf.drawString(28 * mm, 22 * mm, f"Phone: {data.get('phone', '')}")

        qr_path = Path(str(data.get("qr_path", "")))
        if qr_path.is_file():
            pdf.drawImage(str(qr_path), card_width - 25 * mm, 11 * mm, 19 * mm, 19 * mm, preserveAspectRatio=True, mask="auto")

        footer = f"Issued By: {data.get('manager_name', 'Manager')} (ID: {data.get('manager_id', '')}) | Date: {data.get('issue_date', date.today().isoformat())}"
        pdf.setFillColor(colors.HexColor("#94A3B8"))
        pdf.setFont("Helvetica", 5.8)
        pdf.drawCentredString(card_width / 2, 5 * mm, footer)
        pdf.save()
        return destination


class FeeReceiptPDF(PDFExporter):
    """Generate a one-page admission or renewal payment receipt."""

    def generate(self, data: dict[str, Any], output_path: Path) -> Path:
        destination = self._prepare_output(output_path)
        doc = SimpleDocTemplate(str(destination), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
        gym_name, gym_address, gym_phone = self._header_lines()
        styles = getSampleStyleSheet()
        story: list[Any] = [
            Paragraph(gym_name, ParagraphStyle(name="gym", parent=styles["Title"], alignment=TA_CENTER, textColor=colors.HexColor("#06B6D4"))),
            Paragraph(f"{gym_address}<br/>Phone: {gym_phone}", ParagraphStyle(name="contact", parent=styles["Normal"], alignment=TA_CENTER)),
            Spacer(1, 8 * mm),
            Paragraph("PAYMENT RECEIPT", styles["Heading1"]),
        ]
        table = Table([
            ["Member", str(data.get("member_name", ""))],
            ["Member ID", str(data.get("member_code", ""))],
            ["Transaction", str(data.get("tx_type", "Admission/Renewal"))],
            ["Paid Amount", f"BDT {data.get('paid_amount', '0.00')}"],
            ["Remaining Due", f"BDT {data.get('remaining_due', '0.00')}"],
            ["New Expiry Date", str(data.get("new_expiry_date", ""))],
            ["Payment Mode", str(data.get("payment_mode", "Cash"))],
            ["Receipt Date", str(data.get("date", date.today().isoformat()))],
        ], colWidths=[55 * mm, 105 * mm])
        table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#334155")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E2E8F0")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.append(table)
        doc.build(story)
        return destination


class POSInvoicePDF(PDFExporter):
    """Generate a supplement POS invoice."""

    def generate(self, data: dict[str, Any], output_path: Path) -> Path:
        destination = self._prepare_output(output_path)
        doc = SimpleDocTemplate(str(destination), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
        gym_name, gym_address, gym_phone = self._header_lines()
        styles = getSampleStyleSheet()
        story: list[Any] = [
            Paragraph(gym_name, ParagraphStyle(name="posgym", parent=styles["Title"], alignment=TA_CENTER, textColor=colors.HexColor("#06B6D4"))),
            Paragraph(f"SUPPLEMENT POS INVOICE<br/>{gym_address} | {gym_phone}", styles["Heading2"]),
        ]
        rows: list[list[str]] = [["Item", "Qty", "Unit Price", "Line Total"]]
        total = 0.0
        for item in data.get("items", []):
            quantity = int(item.get("qty", 1))
            unit_price = float(item.get("unit_price", 0))
            line_total = quantity * unit_price
            total += line_total
            rows.append([str(item.get("name", "")), str(quantity), f"BDT {unit_price:.2f}", f"BDT {line_total:.2f}"])
        rows.append(["TOTAL", "", "", f"BDT {total:.2f}"])
        table = Table(rows, colWidths=[75 * mm, 20 * mm, 35 * mm, 35 * mm])
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#334155")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")]))
        story.extend([table, Spacer(1, 5 * mm), Paragraph(f"Payment: {data.get('payment_status', 'Cash')}", styles["Heading3"]), Paragraph(f"Customer: {data.get('member_name', 'Walk-in')}", styles["Normal"]), Paragraph(f"Date: {data.get('date', date.today().isoformat())}", styles["Normal"])])
        doc.build(story)
        return destination


class WorkoutDietPDF(PDFExporter):
    """Generate a structured workout and Bangladeshi diet plan."""

    def generate(self, data: dict[str, Any], output_path: Path) -> Path:
        destination = self._prepare_output(output_path)
        page_size = landscape(A4)
        doc = SimpleDocTemplate(str(destination), pagesize=page_size, rightMargin=12 * mm, leftMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm)
        gym_name, gym_address, gym_phone = self._header_lines()
        styles = getSampleStyleSheet()
        story: list[Any] = [
            Paragraph(gym_name, ParagraphStyle(name="plan_gym", parent=styles["Title"], alignment=TA_CENTER, textColor=colors.HexColor("#06B6B4"))),
            Paragraph(f"Workout & Deshi Diet Plan — {data.get('member_name', '')}", styles["Heading1"]),
            Paragraph(f"Trainer: {data.get('trainer_name', '')} | Plan: {data.get('plan_name', 'Custom')}", styles["Normal"]),
        ]
        workout_rows: list[list[str]] = [["Day", "Routine"]]
        workout = data.get("workout", {})
        for day in ("Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"):
            workout_rows.append([day, str(workout.get(day, "Rest / Mobility"))])

        diet_rows: list[list[str]] = [["Meal", "Bangladeshi Diet"]]
        diet = data.get("diet", {})
        for meal in ("Breakfast", "Mid-Morning", "Lunch", "Afternoon", "Dinner"):
            diet_rows.append([meal, str(diet.get(meal, "Rice/dal, fish/chicken, vegetables, fruit"))])

        workout_table = Table(workout_rows, colWidths=[35 * mm, 95 * mm])
        diet_table = Table(diet_rows, colWidths=[35 * mm, 95 * mm])
        table_style = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#334155")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("VALIGN", (0, 0), (-1, -1), "TOP")])
        workout_table.setStyle(table_style)
        diet_table.setStyle(table_style)
        combined = Table([["WORKOUT ROUTINE", "DESHI DIET PLAN"], [workout_table, diet_table]])
        combined.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#06B6D4")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("ALIGN", (0, 0), (-1, 0), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#334155"))]))
        story.append(combined)
        doc.build(story)
        return destination


__all__ = ["PDFExporter", "MemberCardPDF", "FeeReceiptPDF", "POSInvoicePDF", "WorkoutDietPDF"]
