"""Polymorphic smoke-test for every Fitnex PDF exporter."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from services.pdf_engine import (
    FeeReceiptPDF,
    MemberCardPDF,
    POSInvoicePDF,
    PDFExporter,
    WorkoutDietPDF,
)
from services.qr_service import QRService


def test_all_pdf_exporters() -> None:
    output_dir = Path("assets/pdfs")
    output_dir.mkdir(parents=True, exist_ok=True)

    qr_path = QRService().generate("FITNEX-1001")
    jobs: list[tuple[PDFExporter, dict, Path]] = [
        (MemberCardPDF(), {
            "member_name": "Tanvir Ahmed",
            "member_code": "FIT-1001",
            "phone": "01711001001",
            "photo_path": "",
            "qr_path": str(qr_path),
            "manager_name": "Farhana Islam",
            "manager_id": "2",
            "issue_date": date.today().isoformat(),
        }, output_dir / "member_card.pdf"),
        (FeeReceiptPDF(), {
            "member_name": "Tanvir Ahmed",
            "member_code": "FIT-1001",
            "tx_type": "Renewal",
            "paid_amount": "2500.00",
            "remaining_due": "0.00",
            "new_expiry_date": "2027-01-15",
            "payment_mode": "bKash",
            "date": date.today().isoformat(),
        }, output_dir / "fee_receipt.pdf"),
        (POSInvoicePDF(), {
            "member_name": "Mehedi Hasan",
            "payment_status": "Added to Member Due",
            "date": date.today().isoformat(),
            "items": [
                {"name": "Whey Scoop", "qty": 1, "unit_price": 4200},
                {"name": "Mineral Water", "qty": 4, "unit_price": 25},
            ],
        }, output_dir / "pos_invoice.pdf"),
        (WorkoutDietPDF(), {
            "member_name": "Nusrat Jahan",
            "trainer_name": "Arif Rahman",
            "plan_name": "Fat Loss",
            "workout": {
                "Saturday": "Lower body: squat, lunge, hamstring curl",
                "Sunday": "Rest and mobility",
                "Monday": "Upper body: push-ups, rows, shoulder press",
                "Tuesday": "Light cardio and walking",
                "Wednesday": "Full-body circuit",
                "Thursday": "Core and cardio",
                "Friday": "Rest",
            },
            "diet": {
                "Breakfast": "Oats, banana, and 2 boiled eggs",
                "Mid-Morning": "Chira and seasonal fruit",
                "Lunch": "Rice, dal, rui/tilapia fish, vegetables",
                "Afternoon": "Coffee/tea and roasted chira",
                "Dinner": "Chicken breast or fish, vegetables, roti",
            },
        }, output_dir / "workout_diet.pdf"),
    ]

    for exporter, data, out in jobs:
        assert isinstance(exporter, PDFExporter)
        result = exporter.generate(data, out)
        assert result.is_file()
        assert result.stat().st_size > 0
