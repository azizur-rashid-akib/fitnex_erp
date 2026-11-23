"""Supplement mini-POS with stock, cart, due, invoice, and audit workflows."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import flet as ft
from sqlalchemy import or_, select

from config.settings import Settings
from database.db_manager import DatabaseManager
from database.orm_models import MemberORM, SupplementORM, TransactionORM
from models.member_service import MemberService
from models.person import Owner, Person
from services.audit_logger import AuditLogger
from services.pdf_engine import POSInvoicePDF
from ui.theme import ACCENT, BORDER, ERROR, SUCCESS, SURFACE, TEXT_MUTED, TEXT_PRIMARY, WARNING


class MiniPOSView:
    """Shop-floor supplement checkout view for Owner and Manager roles."""

    def __init__(self, page: ft.Page, current_user: Person) -> None:
        if not isinstance(current_user, (Owner, )) and current_user.role != "Manager":
            raise PermissionError("Mini POS is limited to Owners and Managers")
        self.page = page
        self.current_user = current_user
        self.settings = Settings()
        self.db = DatabaseManager()
        self.cart: dict[int, int] = {}
        self.product_grid = ft.GridView(expand=True, runs_count=3, child_aspect_ratio=1.25, spacing=10, run_spacing=10)
        self.cart_column = ft.Column(expand=True, scroll=ft.ScrollMode.ADAPTIVE, spacing=8)
        self.member_dropdown = ft.Dropdown(label="Member (required for Add to Due)", options=[])
        self.payment_mode = ft.Dropdown(label="Cash / bKash", value="Cash", options=[ft.dropdown.Option("Cash"), ft.dropdown.Option("bKash")])
        self.total_text = ft.Text("BDT 0.00", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)

    def build(self) -> ft.Control:
        search = ft.TextField(label="Search supplements", expand=True, prefix_icon=ft.Icons.SEARCH)
        low_stock_banner = ft.Container(visible=False, bgcolor="#451A03", border=ft.Border.all(1, WARNING), border_radius=10, padding=10)
        low_stock_text = ft.Text("", color=WARNING, weight=ft.FontWeight.BOLD)
        low_stock_banner.content = ft.Row([low_stock_text, ft.IconButton(icon=ft.Icons.CLOSE, tooltip="Dismiss", on_click=lambda _: dismiss_low_stock())])

        def dismiss_low_stock() -> None:
            low_stock_banner.visible = False
            self.page.update()

        def refresh_products(_: ft.ControlEvent | None = None) -> None:
            needle = (search.value or "").strip()
            with self.db.get_session() as session:
                statement = select(SupplementORM)
                if needle:
                    like = f"%{needle}%"
                    statement = statement.where(or_(SupplementORM.item_name.ilike(like), SupplementORM.category.ilike(like)))
                products = list(session.scalars(statement.order_by(SupplementORM.item_name)))

            low_stock = [p for p in products if p.stock_qty <= p.low_stock_threshold]
            if low_stock:
                low_stock_text.value = "LOW STOCK: " + ", ".join(f"{p.item_name} ({p.stock_qty})" for p in low_stock)
                low_stock_banner.visible = True
            else:
                low_stock_banner.visible = False

            self.product_grid.controls.clear()
            for product in products:
                def add(product_id: int = product.id) -> None:
                    with self.db.get_session() as session:
                        item = session.get(SupplementORM, product_id)
                        if item is None:
                            return
                        stock = item.stock_qty
                    if stock <= self.cart.get(product_id, 0):
                        return
                    self.cart[product_id] = self.cart.get(product_id, 0) + 1
                    self.refresh_cart()

                stock_color = ERROR if product.stock_qty == 0 else (WARNING if product.stock_qty <= product.low_stock_threshold else SUCCESS)
                self.product_grid.controls.append(ft.Container(bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=14, padding=14, content=ft.Column([
                    ft.Text(product.item_name, weight=ft.FontWeight.BOLD, size=16, color=TEXT_PRIMARY),
                    ft.Text(product.category, size=11, color=TEXT_MUTED),
                    ft.Row([ft.Text(f"BDT {Decimal(str(product.unit_price)):,.2f}", weight=ft.FontWeight.BOLD, color=ACCENT), ft.Container(border=ft.Border.all(1, stock_color), border_radius=999, padding=ft.Padding.symmetric(horizontal=8, vertical=4), content=ft.Text(str(product.stock_qty), size=11, color=stock_color))], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ElevatedButton("+ Add to Cart", bgcolor=ACCENT, disabled=product.stock_qty <= 0, on_click=lambda _: add(product.id)),
                ], spacing=8)))

            with self.db.get_session() as session:
                members = list(session.scalars(select(MemberORM).order_by(MemberORM.full_name)))
            self.member_dropdown.options = [ft.dropdown.Option(str(member.id), f"{member.full_name} ({member.member_code})") for member in members]
            self.page.update()

        search.on_change = refresh_products

        restock_modal = self._build_restock_modal(refresh_products)

        def open_restock(_: ft.ControlEvent) -> None:
            self.page.show_dialog(restock_modal)

        left = ft.Column([
            ft.Row([ft.Text("Supplement POS", size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), ft.ElevatedButton("Restock / Add Item", icon=ft.Icons.ADD_BOX, bgcolor=ACCENT, on_click=open_restock)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            low_stock_banner,
            ft.Row([search], spacing=8),
            self.product_grid,
        ], expand=True, spacing=10)

        right = ft.Container(width=360, bgcolor=SURFACE, border=ft.Border.all(1, BORDER), border_radius=14, padding=14, content=ft.Column([
            ft.Text("Cart & Checkout", size=20, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            self.cart_column,
            ft.Divider(color=BORDER),
            ft.Row([ft.Text("Total", weight=ft.FontWeight.BOLD, color=TEXT_MUTED), self.total_text], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            self.member_dropdown,
            self.payment_mode,
            ft.ElevatedButton("Pay Cash / bKash", icon=ft.Icons.PAYMENTS, bgcolor=SUCCESS, expand=True, on_click=self._checkout_cash),
            ft.ElevatedButton("Add to Member Due", icon=ft.Icons.RECEIPT_LONG, bgcolor=WARNING, expand=True, on_click=self._checkout_due),
        ], spacing=10, scroll=ft.ScrollMode.ADAPTIVE))

        refresh_products()
        return ft.Row([left, right], expand=True, spacing=12)

    def refresh_cart(self) -> None:
        self.cart_column.controls.clear()
        total = Decimal("0.00")
        with self.db.get_session() as session:
            for supplement_id, quantity in list(self.cart.items()):
                item = session.get(SupplementORM, supplement_id)
                if item is None:
                    continue
                line_total = Decimal(str(item.unit_price)) * quantity
                total += line_total

                def change_quantity(_, product_id: int = supplement_id, delta: int = 1) -> None:
                    current = self.cart.get(product_id, 0) + delta
                    if current <= 0:
                        self.cart.pop(product_id, None)
                    else:
                        with self.db.get_session() as session:
                            stock = session.get(SupplementORM, product_id)
                            if stock and current > stock.stock_qty:
                                current = stock.stock_qty
                        self.cart[product_id] = current
                    self.refresh_cart()

                self.cart_column.controls.append(ft.Container(bgcolor="#111827", border_radius=10, padding=8, content=ft.Row([
                    ft.Column([ft.Text(item.item_name, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY), ft.Text(f"BDT {Decimal(str(item.unit_price)):,.2f}", size=11, color=TEXT_MUTED)], expand=True),
                    ft.IconButton(icon=ft.Icons.REMOVE, on_click=lambda e, pid=supplement_id: change_quantity(e, pid, -1)),
                    ft.Text(str(quantity), weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ft.IconButton(icon=ft.Icons.ADD, on_click=lambda e, pid=supplement_id: change_quantity(e, pid, 1)),
                ])))
        self.total_text.value = f"BDT {total:,.2f}"
        self.page.update()

    def _get_cart_snapshot(self) -> tuple[list[dict[str, object]], Decimal]:
        items: list[dict[str, object]] = []
        total = Decimal("0.00")
        with self.db.get_session() as session:
            for supplement_id, quantity in self.cart.items():
                item = session.get(SupplementORM, supplement_id)
                if item is None:
                    continue
                if quantity > item.stock_qty:
                    raise ValueError(f"Insufficient stock for {item.item_name}")
                unit = Decimal(str(item.unit_price))
                line = unit * quantity
                total += line
                items.append({"id": item.id, "name": item.item_name, "qty": quantity, "unit_price": unit, "line_total": line})
        if not items:
            raise ValueError("Cart is empty")
        return items, total

    def _generate_invoice(self, items: list[dict[str, object]], payment_status: str, member_name: str = "Walk-in") -> Path:
        output = self.settings.ASSETS_DIR / "pdfs"
        output.mkdir(parents=True, exist_ok=True)
        timestamp = __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S")
        path = output / f"pos_invoice_{timestamp}.pdf"
        return POSInvoicePDF(self.settings).generate({"items": items, "payment_status": payment_status, "member_name": member_name}, path)

    def _checkout_cash(self, _: ft.ControlEvent) -> None:
        try:
            items, total = self._get_cart_snapshot()
            mode = self.payment_mode.value or "Cash"
            if mode not in {"Cash", "bKash"}:
                raise ValueError("Invalid payment mode")

            with self.db.get_session() as session:
                for item in items:
                    supplement = session.get(SupplementORM, int(item["id"]))
                    if supplement:
                        supplement.stock_qty -= int(item["qty"])
                        session.add(TransactionORM(member_id=None, staff_id=self.current_user.id, supplement_id=supplement.id, tx_type="POS_Cash", amount=Decimal(str(item["line_total"])), payment_mode=mode, notes=f"POS sale: {item['name']} x{item['qty']}"))

            invoice = self._generate_invoice(items, mode)
            AuditLogger(self.db).log_action(self.current_user.id, "POS_CASH_SALE", "Supplement POS", f"Sold {len(items)} line(s) for BDT {total:.2f} via {mode}; invoice {invoice.name}")
            self.cart.clear()
            self.refresh_cart()
            self._show_message(f"Payment complete. Invoice: {invoice.name}", SUCCESS)
            self._refresh_product_stock()
        except Exception as exc:
            self._show_message(str(exc), ERROR)

    def _checkout_due(self, _: ft.ControlEvent) -> None:
        try:
            if not self.member_dropdown.value:
                raise ValueError("Select a member before adding to due")
            member_id = int(self.member_dropdown.value)
            items, total = self._get_cart_snapshot()

            with self.db.get_session() as session:
                member = session.get(MemberORM, member_id)
                if member is None:
                    raise LookupError("Member not found")
                member_name = member.full_name
                qr_token = member.qr_token
                due_before = Decimal(str(member.due_balance))
                for item in items:
                    supplement = session.get(SupplementORM, int(item["id"]))
                    if supplement:
                        supplement.stock_qty -= int(item["qty"])

            service = MemberService(member_id, due_before, qr_token, self.db)
            new_due = service.add_due(total, self.current_user)
            invoice = self._generate_invoice(items, "Added to Member Due", member_name)
            AuditLogger(self.db).log_action(self.current_user.id, "POS_DUE_SALE", f"Member:{member_id}", f"Added POS total BDT {total:.2f} to due. New due BDT {new_due:.2f}; invoice {invoice.name}")
            self.cart.clear()
            self.refresh_cart()
            self._show_message(f"Added to due. Remaining due: BDT {new_due:.2f}", SUCCESS)
            self._refresh_product_stock()
        except Exception as exc:
            self._show_message(str(exc), ERROR)

    def _build_restock_modal(self, refresh_callback) -> ft.AlertDialog:
        name = ft.TextField(label="Item Name")
        category = ft.TextField(label="Category")
        price = ft.TextField(label="Unit Price (BDT)", keyboard_type=ft.KeyboardType.NUMBER)
        stock = ft.TextField(label="Stock Quantity", keyboard_type=ft.KeyboardType.NUMBER)
        threshold = ft.TextField(label="Low Stock Threshold", keyboard_type=ft.KeyboardType.NUMBER)
        message = ft.Text("", color=TEXT_MUTED)

        def save(_: ft.ControlEvent) -> None:
            try:
                if not name.value or not category.value:
                    raise ValueError("Item name and category are required")
                unit_price = Decimal(price.value or "0")
                quantity = int(stock.value or "0")
                low = int(threshold.value or "0")
                if unit_price <= 0 or quantity < 0 or low < 0:
                    raise ValueError("Use positive price and non-negative stock values")
                with self.db.get_session() as session:
                    item = session.scalar(select(SupplementORM).where(SupplementORM.item_name == name.value.strip()))
                    if item:
                        item.unit_price = unit_price
                        item.stock_qty = quantity
                        item.low_stock_threshold = low
                        action = "SUPPLEMENT_RESTOCK"
                        details = f"Restocked {item.item_name} to {quantity} units"
                    else:
                        item = SupplementORM(item_name=name.value.strip(), category=category.value.strip(), unit_price=unit_price, stock_qty=quantity, low_stock_threshold=low)
                        session.add(item)
                        action = "SUPPLEMENT_ADD"
                        details = f"Added supplement {name.value.strip()} with {quantity} units"
                AuditLogger(self.db).log_action(self.current_user.id, action, f"Supplement:{name.value.strip()}", details)
                dialog.open = False
                refresh_callback()
                self._show_message("Supplement inventory saved", SUCCESS)
            except Exception as exc:
                message.value = str(exc); message.color = ERROR
                self.page.update()

        dialog = ft.AlertDialog(modal=True, title=ft.Text("Restock / Add Supplement"), content=ft.Container(width=420, content=ft.Column([name, category, price, stock, threshold, message], tight=True)), actions=[ft.TextButton("Cancel", on_click=lambda _: close()), ft.ElevatedButton("Save", bgcolor=ACCENT, on_click=save)])

        def close() -> None:
            dialog.open = False
            self.page.update()

        return dialog

    def _refresh_product_stock(self) -> None:
        self.build()
        self.page.update()

    def _show_message(self, text: str, color: str) -> None:
        snack = ft.SnackBar(ft.Text(text), bgcolor=color)
        self.page.open(snack)


__all__ = ["MiniPOSView"]
