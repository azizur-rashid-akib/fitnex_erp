"""Fitnex ERP dark Material 3 theme and reusable controls."""

from __future__ import annotations

import flet as ft

# Flet 1.1.3 removed the legacy ElevatedButton export.
# Preserve existing UI call sites with the supported Button API.
if not hasattr(ft, "ElevatedButton"):
    ft.ElevatedButton = ft.Button

BACKGROUND = "#0F172A"
SURFACE = "#1E293B"
BORDER = "#334155"
ACCENT = "#06B6D4"
SUCCESS = "#10B981"
ERROR = "#EF4444"
WARNING = "#F59E0B"
TEXT_PRIMARY = "#F8FAFC"
TEXT_MUTED = "#94A3B8"


def fitnex_theme() -> ft.Theme:
    """Return the application dark theme configuration."""
    return ft.Theme(
        use_material3=True,
        scaffold_bgcolor=BACKGROUND,
        color_scheme=ft.ColorScheme(
            primary=ACCENT,
            on_primary=BACKGROUND,
            surface=SURFACE,
            on_surface=TEXT_PRIMARY,
            surface_container=SURFACE,
            surface_container_high=BORDER,
            surface_container_highest="#475569",
            error=ERROR,
            on_error=TEXT_PRIMARY,
        ),
    )


def metric_card(title: str, value: str, icon: str, accent_color: str) -> ft.Container:
    """Create a compact elevated KPI card with an accent icon."""
    return ft.Container(
        bgcolor=SURFACE,
        border=ft.Border.all(1, BORDER),
        border_radius=14,
        padding=18,
        content=ft.Row([
            ft.Container(
                width=44,
                height=44,
                border_radius=12,
                bgcolor=f"{accent_color}26",
                alignment=ft.Alignment(0, 0),
                content=ft.Text(icon, size=20, weight=ft.FontWeight.BOLD, color=accent_color),
            ),
            ft.Column([
                ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ft.Text(value, size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ], spacing=3),
        ], spacing=14),
    )


def status_badge(status: str) -> ft.Container:
    """Create a status badge with the Fitnex Active/Frozen/Expired palette."""
    normalized = status.strip().title()
    palette = {
        "Active": (SUCCESS, "#052E16"),
        "Frozen": (WARNING, "#451A03"),
        "Expired": (ERROR, "#450A0A"),
    }
    foreground, background = palette.get(normalized, (TEXT_MUTED, BORDER))
    return ft.Container(
        bgcolor=background,
        border=ft.Border.all(1, foreground),
        border_radius=999,
        padding=ft.Padding.symmetric(horizontal=10, vertical=5),
        content=ft.Text(normalized, size=11, weight=ft.FontWeight.BOLD, color=foreground),
    )


__all__ = ["BACKGROUND", "SURFACE", "BORDER", "ACCENT", "SUCCESS", "ERROR", "WARNING", "TEXT_PRIMARY", "TEXT_MUTED", "fitnex_theme", "metric_card", "status_badge"]
