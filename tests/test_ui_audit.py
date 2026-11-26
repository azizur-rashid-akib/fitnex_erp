"""Automated UI audit tests for Material 3 color mapping, contrast, and event handlers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import flet as ft
import pytest
from sqlalchemy import select

from database.db_manager import DatabaseManager
from database.orm_models import MemberORM, SupplementORM, UserORM
from models.person import Manager, Member, Owner, Trainer
from ui.app_shell import AppShell
from ui.license_view import LicenseView
from ui.login_view import LoginView
from ui.manager_dashboard import ManagerDashboard
from ui.member_portal import MemberPortalView
from ui.owner_dashboard import OwnerDashboard
from ui.pos_view import MiniPOSView
from ui.scanner_modal import QRScannerModal
from ui.theme import (
    ACCENT,
    BACKGROUND,
    BORDER,
    CANVAS,
    ERROR,
    ERROR_BANNER,
    ERROR_SURFACE,
    INFO_SURFACE,
    ON_ERROR_SURFACE,
    ON_SUCCESS_SURFACE,
    SUCCESS,
    SUCCESS_SURFACE,
    SURFACE,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WARNING,
    WARNING_SURFACE,
    fitnex_theme,
    show_snackbar,
)
from ui.trainer_dashboard import TrainerDashboard


def _hex_to_rgb(hex_color: str) -> tuple[float, float, float]:
    value = hex_color.lstrip("#")
    if len(value) == 8:
        value = value[2:]
    r = int(value[0:2], 16) / 255.0
    g = int(value[2:4], 16) / 255.0
    b = int(value[4:6], 16) / 255.0
    return r, g, b


def _relative_luminance(hex_color: str) -> float:
    def channel(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _hex_to_rgb(hex_color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(fg_hex)
    l2 = _relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


@dataclass
class DummyPage:
    """Minimal page stub capturing shown dialogs, snackbars, and update counts."""

    theme_mode: ft.ThemeMode = ft.ThemeMode.DARK
    theme: ft.Theme | None = None
    dark_theme: ft.Theme | None = None
    bgcolor: str = BACKGROUND
    overlay: list[Any] = field(default_factory=list)
    dialogs: list[Any] = field(default_factory=list)
    updates: int = 0

    def update(self) -> None:
        self.updates += 1

    def show_dialog(self, dialog: Any) -> None:
        dialog.open = True
        self.dialogs.append(dialog)

    def pop_dialog(self) -> Any:
        if self.dialogs:
            dlg = self.dialogs.pop()
            dlg.open = False
            return dlg
        return None


def _walk_controls(root: Any) -> list[Any]:
    visited: list[Any] = []

    def visit(node: Any) -> None:
        if node is None:
            return
        visited.append(node)
        for attr in ("content", "leading", "trailing"):
            child = getattr(node, attr, None)
            if isinstance(child, ft.Control):
                visit(child)
        for list_attr in ("controls", "tabs", "actions", "destinations", "rows"):
            items = getattr(node, list_attr, None)
            if isinstance(items, list):
                for item in items:
                    visit(item)
        cells = getattr(node, "cells", None)
        if isinstance(cells, list):
            for cell in cells:
                visit(cell)

    visit(root)
    return visited


def _assert_buttons_have_handlers_and_contrast(root: Any, label: str) -> None:
    controls = _walk_controls(root)
    for ctrl in controls:
        if isinstance(ctrl, ft.Button):
            assert callable(ctrl.on_click), f"[{label}] Button {ctrl.content!r} missing on_click"
            if isinstance(ctrl.bgcolor, str) and ctrl.bgcolor.startswith("#"):
                fg = ctrl.color if isinstance(ctrl.color, str) and ctrl.color.startswith("#") else TEXT_PRIMARY
                ratio = contrast_ratio(fg, ctrl.bgcolor)
                assert ratio >= 4.5, f"[{label}] Low contrast ({ratio:.2f}) on Button {ctrl.content!r}: fg={fg} bg={ctrl.bgcolor}"
        elif isinstance(ctrl, ft.TextButton):
            assert callable(ctrl.on_click), f"[{label}] TextButton {ctrl.content!r} missing on_click"
        elif isinstance(ctrl, ft.IconButton):
            assert callable(ctrl.on_click), f"[{label}] IconButton {ctrl.icon!r} missing on_click"
        elif isinstance(ctrl, ft.NavigationRail):
            assert callable(ctrl.on_change), f"[{label}] NavigationRail missing on_change"
            for dest in ctrl.destinations or []:
                if isinstance(dest.selected_icon, ft.Icon) and isinstance(dest.selected_icon.color, str):
                    assert contrast_ratio(dest.selected_icon.color, ACCENT) >= 4.5


@pytest.fixture(scope="module")
def seeded_db() -> DatabaseManager:
    from database.seed_data import seed_data

    seed_data()
    return DatabaseManager()


def test_material3_color_scheme_contrast() -> None:
    theme = fitnex_theme()
    assert theme.use_material3 is True
    cs = theme.color_scheme
    assert cs is not None

    pairs = [
        ("on_primary/primary", cs.on_primary, cs.primary),
        ("on_primary_container/primary_container", cs.on_primary_container, cs.primary_container),
        ("on_secondary/secondary", cs.on_secondary, cs.secondary),
        ("on_secondary_container/secondary_container", cs.on_secondary_container, cs.secondary_container),
        ("on_tertiary/tertiary", cs.on_tertiary, cs.tertiary),
        ("on_tertiary_container/tertiary_container", cs.on_tertiary_container, cs.tertiary_container),
        ("on_error/error", cs.on_error, cs.error),
        ("on_error_container/error_container", cs.on_error_container, cs.error_container),
        ("on_surface/surface", cs.on_surface, cs.surface),
        ("on_surface_variant/surface", cs.on_surface_variant, cs.surface),
        ("on_inverse_surface/inverse_surface", cs.on_inverse_surface, cs.inverse_surface),
        ("ACCENT/SURFACE", ACCENT, SURFACE),
        ("TEXT_MUTED/CANVAS", TEXT_MUTED, CANVAS),
        ("TEXT_PRIMARY/ERROR_BANNER", TEXT_PRIMARY, ERROR_BANNER),
        ("ON_SUCCESS_SURFACE/SUCCESS_SURFACE", ON_SUCCESS_SURFACE, SUCCESS_SURFACE),
        ("ON_ERROR_SURFACE/ERROR_SURFACE", ON_ERROR_SURFACE, ERROR_SURFACE),
    ]
    for name, fg, bg in pairs:
        assert isinstance(fg, str) and isinstance(bg, str), f"Missing M3 token for {name}"
        ratio = contrast_ratio(fg, bg)
        assert ratio >= 4.5, f"Contrast too low for {name}: {ratio:.2f} ({fg} on {bg})"


def test_all_views_and_dialogs_have_contrast_and_active_handlers(seeded_db: DatabaseManager) -> None:
    page = DummyPage()
    with seeded_db.get_session() as session:
        owner_orm = session.scalar(select(UserORM).where(UserORM.role == "Owner"))
        manager_orm = session.scalar(select(UserORM).where(UserORM.role == "Manager"))
        trainer_orm = session.scalar(select(UserORM).where(UserORM.role == "Trainer"))
        member_orm = session.scalar(select(MemberORM))
        assert owner_orm and manager_orm and trainer_orm and member_orm
        owner = Owner(owner_orm.id, owner_orm.full_name)
        manager = Manager(manager_orm.id, manager_orm.full_name, secret_pin_hash=manager_orm.secret_pin_hash)
        trainer = Trainer(trainer_orm.id, trainer_orm.full_name)
        member = Member(member_orm.id, member_orm.full_name, member_orm.phone, member_orm.member_code, member_orm.qr_token)
        member_id = member_orm.id

    views: list[tuple[str, ft.Control]] = [
        ("LicenseView", LicenseView(page, lambda: None).build()),
        ("LoginView", LoginView(page, lambda _: None).build()),
        ("OwnerShell", AppShell(page, owner, lambda: None).build()),
        ("ManagerShell", AppShell(page, manager, lambda: None).build()),
        ("TrainerShell", AppShell(page, trainer, lambda: None).build()),
        ("MemberShell", AppShell(page, member, lambda: None).build()),
        ("OwnerDashboard", OwnerDashboard(page, owner).build()),
        ("ManagerDashboard", ManagerDashboard(page, manager).build()),
        ("TrainerDashboard", TrainerDashboard(page, trainer).build()),
        ("MiniPOSView", MiniPOSView(page, owner).build()),
        ("MemberPortalView", MemberPortalView(page, member).build()),
    ]

    for name, view in views:
        _assert_buttons_have_handlers_and_contrast(view, name)

    # Verify interactive dialogs open cleanly and pass contrast/handler checks
    mgr_dash = ManagerDashboard(page, manager)
    mgr_dash.build()
    mgr_dash._open_new_member()
    mgr_dash._open_freeze()
    mgr_dash._collect_payment(member_id)
    mgr_dash._show_details(member_id)

    scanner = QRScannerModal(page, manager)
    scanner.open()

    for idx, dlg in enumerate(page.dialogs):
        _assert_buttons_have_handlers_and_contrast(dlg, f"Dialog-{idx}")

    # Verify SnackBar contrast across all variants
    page.dialogs.clear()
    for variant in ("success", "error", "warning", "info"):
        show_snackbar(page, f"Test {variant}", variant)
    assert len(page.dialogs) == 4
    for snack in page.dialogs:
        text_controls = [c for c in _walk_controls(snack) if isinstance(c, ft.Text)]
        assert text_controls
        assert contrast_ratio(text_controls[0].color, snack.bgcolor) >= 4.5


def test_pos_add_to_cart_buttons_bind_distinct_products(seeded_db: DatabaseManager) -> None:
    page = DummyPage()
    with seeded_db.get_session() as session:
        owner_orm = session.scalar(select(UserORM).where(UserORM.role == "Owner"))
        products = list(session.scalars(select(SupplementORM).where(SupplementORM.stock_qty > 0).order_by(SupplementORM.item_name)))
        assert owner_orm and len(products) >= 2
        owner = Owner(owner_orm.id, owner_orm.full_name)
        first_id = products[0].id
        second_id = products[1].id

    pos = MiniPOSView(page, owner)
    pos.build()
    add_buttons = [c for c in _walk_controls(pos.product_grid) if isinstance(c, ft.Button) and c.content == "+ Add to Cart"]
    assert len(add_buttons) >= 2

    add_buttons[0].on_click(None)
    assert first_id in pos.cart and second_id not in pos.cart

    add_buttons[1].on_click(None)
    assert pos.cart[first_id] == 1 and pos.cart[second_id] == 1


def test_owner_shell_navigation_and_expense_reopen(seeded_db: DatabaseManager) -> None:
    page = DummyPage()
    with seeded_db.get_session() as session:
        owner_orm = session.scalar(select(UserORM).where(UserORM.role == "Owner"))
        assert owner_orm
        owner = Owner(owner_orm.id, owner_orm.full_name)

    shell = AppShell(page, owner, lambda: None).build()
    rails = [c for c in _walk_controls(shell) if isinstance(c, ft.NavigationRail)]
    assert len(rails) == 1
    rail = rails[0]

    # Attach update no-op on content column since shell isn't mounted on a real socket page
    content_col = shell.content.controls[1].controls[1].content
    content_col.update = lambda: None

    # Index 2 is "staff_management" -> OwnerDashboard tab 1
    rail.selected_index = 2
    rail.on_change(type("Evt", (), {"control": rail})())
    tabs_list = [c for c in _walk_controls(content_col) if isinstance(c, ft.Tabs)]
    assert tabs_list and tabs_list[0].selected_index == 1

    # Index 5 is "audit_logs_read_only" -> OwnerDashboard tab 2
    rail.selected_index = 5
    rail.on_change(type("Evt", (), {"control": rail})())
    tabs_list = [c for c in _walk_controls(content_col) if isinstance(c, ft.Tabs)]
    assert tabs_list and tabs_list[0].selected_index == 2

    # Index 7 is "mini_pos" -> MiniPOSView
    rail.selected_index = 7
    rail.on_change(type("Evt", (), {"control": rail})())
    assert any(isinstance(c, ft.Text) and c.value == "Supplement POS" for c in _walk_controls(content_col))

    # Re-opening Record Expense dialog twice must produce fresh dialogs without RuntimeError
    owner_dash = OwnerDashboard(page, owner)
    overview = owner_dash.financial_overview()
    record_btn = [c for c in _walk_controls(overview) if isinstance(c, ft.Button) and c.content == "Record Expense"][0]
    record_btn.on_click(None)
    record_btn.on_click(None)
    assert len(page.dialogs) == 2
    assert page.dialogs[0] is not page.dialogs[1]


def test_scanner_modal_banner_contrast_and_live_update(seeded_db: DatabaseManager) -> None:
    page = DummyPage()
    with seeded_db.get_session() as session:
        manager_orm = session.scalar(select(UserORM).where(UserORM.role == "Manager"))
        active_member = session.scalar(select(MemberORM).where(MemberORM.status == "Active", MemberORM.due_balance == 0))
        assert manager_orm and active_member
        manager = Manager(manager_orm.id, manager_orm.full_name, secret_pin_hash=manager_orm.secret_pin_hash)
        token = active_member.qr_token

    scanner = QRScannerModal(page, manager)
    scanner.open()
    dlg = page.dialogs[-1]
    usb_input = [c for c in _walk_controls(dlg) if isinstance(c, ft.TextField)][0]
    usb_input.value = token
    updates_before = page.updates
    usb_input.on_submit(None)
    assert page.updates > updates_before

    # Check ACTIVE banner text contrast (should be >= 4.5:1)
    active_texts = [c for c in _walk_controls(dlg) if isinstance(c, ft.Text) and c.value == "ACTIVE - ACCESS GRANTED"]
    assert active_texts
    assert contrast_ratio(active_texts[0].color, SUCCESS) >= 4.5

    # Unknown token should render high-contrast ERROR_BANNER
    usb_input.value = "FITNEX-ZZZZ"
    usb_input.on_submit(None)
    unknown_texts = [c for c in _walk_controls(dlg) if isinstance(c, ft.Text) and "UNKNOWN CARD" in (c.value or "")]
    assert unknown_texts
    assert contrast_ratio(unknown_texts[0].color, ERROR_BANNER) >= 4.5
