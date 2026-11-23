"""Offline FastAPI member portal served on the gym LAN."""

from __future__ import annotations

import socket
import threading
from html import escape

import bcrypt
import qrcode
import uvicorn
from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import FitnessRecordORM, FreezeLogORM, MemberORM, UserORM


class LocalPortalServer:
    """Run a daemon FastAPI member portal and maintain the wall QR asset."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.db = DatabaseManager()
        self.app = FastAPI(title="Fitnex Local Member Portal")
        self.thread: threading.Thread | None = None
        self._register_routes()

    def get_lan_ip(self) -> str:
        """Detect the PC LAN IP without external internet access."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect(("8.8.8.8", 80))
                return sock.getsockname()[0]
        except OSError:
            try:
                return socket.gethostbyname(socket.gethostname())
            except OSError:
                return "127.0.0.1"

    @property
    def lan_url(self) -> str:
        return f"http://{self.get_lan_ip()}:{self.settings.PORTAL_PORT}"

    def generate_portal_qr(self) -> str:
        """Generate the printable LAN portal QR PNG and return its path."""
        qr_path = self.settings.ASSETS_DIR / "qr_codes" / "wifi_portal_qr.png"
        qr_path.parent.mkdir(parents=True, exist_ok=True)
        image = qrcode.make(self.lan_url)
        image.save(qr_path)
        return str(qr_path)

    def start(self) -> threading.Thread:
        """Start uvicorn on a non-blocking daemon thread."""
        if self.thread and self.thread.is_alive():
            return self.thread
        self.generate_portal_qr()
        config = uvicorn.Config(self.app, host="0.0.0.0", port=self.settings.PORTAL_PORT, log_level="warning")
        server = uvicorn.Server(config)
        self.thread = threading.Thread(target=server.run, daemon=True, name="FitnexLocalPortal")
        self.thread.start()
        return self.thread

    def _page(self, body: str, title: str = "Fitnex Member Portal") -> HTMLResponse:
        html = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>{escape(title)}</title><style>body{{margin:0;background:#0F172A;color:#F8FAFC;font-family:Arial,sans-serif}}main{{max-width:760px;margin:auto;padding:18px}}.card{{background:#1E293B;border:1px solid #334155;border-radius:16px;padding:16px;margin:12px 0}}input,button{{width:100%;box-sizing:border-box;padding:13px;margin:7px 0;border-radius:10px;border:1px solid #334155;font-size:16px}}input{{background:#0F172A;color:#fff}}button{{background:#06B6D4;color:#0F172A;font-weight:bold}}.badge{{display:inline-block;padding:7px 12px;border-radius:99px;font-weight:bold}}.active{{background:#10B981;color:#052e16}}.expired{{background:#EF4444;color:#fff}}.frozen{{background:#F59E0B;color:#451a03}}svg{{width:100%;height:220px;background:#0F172A;border-radius:12px}}pre{{white-space:pre-wrap;color:#CBD5E1}}</style></head><body><main>{body}</main></body></html>"""
        return HTMLResponse(html)

    def _register_routes(self) -> None:
        @self.app.get("/", response_class=HTMLResponse)
        def login_page() -> HTMLResponse:
            return self._page("""
            <div class="card"><h2>Fitnex Member Portal</h2><p>Gym Wi-Fi Self-Service</p>
            <form method="post" action="/dashboard"><label>Member Code</label><input name="member_code" required placeholder="FIT-1001">
            <label>4-digit PIN</label><input name="pin" required inputmode="numeric" maxlength="4" pattern="[0-9]{4}" type="password">
            <button type="submit">Open My Dashboard</button></form></div>""")

        @self.app.post("/dashboard", response_class=HTMLResponse)
        def dashboard(member_code: str = Form(...), pin: str = Form(...)) -> HTMLResponse:
            with self.db.get_session() as session:
                member = session.scalar(select(MemberORM).where(MemberORM.member_code == member_code.strip()))
                if member is None or not bcrypt.checkpw(pin.encode("utf-8"), member.member_pin_hash.encode("utf-8")):
                    return self._page('<div class="card"><h2>Login Failed</h2><p>Invalid member code or PIN.</p><a href="/">Try again</a></div>')

                records = list(session.scalars(select(FitnessRecordORM).where(FitnessRecordORM.member_id == member.id).order_by(FitnessRecordORM.recorded_at.asc())))
                freezes = list(session.scalars(select(FreezeLogORM).where(FreezeLogORM.member_id == member.id).order_by(FreezeLogORM.freeze_start.desc())))
                trainer = session.get(UserORM, member.assigned_trainer_id) if member.assigned_trainer_id else None

                status = escape(member.status)
                status_class = status.lower()
                latest = records[-1] if records else None
                workout = escape(latest.workout_plan if latest and latest.workout_plan else "No workout plan assigned yet.")
                diet = escape(latest.diet_chart if latest and latest.diet_chart else "No diet chart assigned yet.")
                freeze_text = "No active freeze"
                if member.status == "Frozen" and freezes:
                    freeze_text = f"{freezes[0].freeze_start.isoformat()} to {freezes[0].new_expiry_date.isoformat()}"

                weights = [float(record.weight_kg) for record in records]
                if weights:
                    low, high = min(weights), max(weights)
                    span = high - low or 1
                    points = " ".join(f"{40+i*(620/max(1,len(weights)-1)):.1f},{190-(value-low)*150/span:.1f}" for i, value in enumerate(weights))
                    chart = f'<svg viewBox="0 0 700 220" role="img"><polyline fill="none" stroke="#06B6D4" stroke-width="6" points="{points}"/><text x="20" y="20" fill="#94A3B8">Weight (kg): {escape(str(weights[0]))} → {escape(str(weights[-1]))}</text></svg>'
                else:
                    chart = '<svg viewBox="0 0 700 220"><text x="240" y="110" fill="#94A3B8">No weight history</text></svg>'

                name = escape(member.full_name)
                phone = escape(member.phone)
                expiry = escape(member.expiry_date.isoformat())
                due = f"{float(member.due_balance):,.2f}"
                trainer_name = escape(trainer.full_name if trainer else "Not assigned")

            return self._page(f'''
            <h2>{name}</h2><div class="card"><span class="badge {status_class}">{status}</span>
            <p><b>Member Code:</b> {escape(member_code)}</p><p><b>Expiry:</b> {expiry}</p><p><b>Pending Due:</b> BDT {due}</p>
            <p><b>Freeze:</b> {escape(freeze_text)}</p><p><b>Trainer:</b> {trainer_name}</p></div>
            <div class="card"><h3>Weight Progression</h3>{chart}</div>
            <div class="card"><h3>Workout Routine</h3><pre>{workout}</pre></div>
            <div class="card"><h3>Deshi Diet Chart</h3><pre>{diet}</pre></div>
            <div class="card"><a href="/" style="color:#06B6D4">Log out</a></div>''')


__all__ = ["LocalPortalServer"]
