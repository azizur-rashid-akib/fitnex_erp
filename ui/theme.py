"""Fitnex ERP dark Material 3 theme and reusable controls."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

BACKGROUND = "#0F172A"
SURFACE = "#1E293B"
BORDER = "#334155"
ACCENT = "#06B6D4"
SUCCESS = "#10B981"
ERROR = "#EF4444"
ERROR_BANNER = "#B91C1C"
WARNING = "#F59E0B"
TEXT_PRIMARY = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
CANVAS = "#111827"
INFO_SURFACE = "#0C4A6E"
SUCCESS_SURFACE = "#052E16"
WARNING_SURFACE = "#451A03"
ERROR_SURFACE = "#450A0A"
ON_SUCCESS_SURFACE = "#A7F3D0"
ON_WARNING_SURFACE = "#FDE68A"
ON_ERROR_SURFACE = "#FECACA"

_LIGHT_BACKGROUNDS = {ACCENT, SUCCESS, WARNING, "#38BDF8"}


def contrast_foreground(bgcolor: str | None) -> str:
    """Return an accessible foreground color for a given background hex color."""
    if bgcolor in _LIGHT_BACKGROUNDS:
        return BACKGROUND
    return TEXT_PRIMARY


def fitnex_theme() -> ft.Theme:
    """Return the application dark Material 3 theme configuration."""
    return ft.Theme(
        use_material3=True,
        scaffold_bgcolor=BACKGROUND,
        canvas_color=CANVAS,
        card_bgcolor=SURFACE,
        divider_color=BORDER,
        hint_color=TEXT_MUTED,
        disabled_color=TEXT_MUTED,
        navigation_rail_theme=ft.NavigationRailTheme(
            bgcolor=SURFACE,
            indicator_color=ACCENT,
            selected_label_text_style=ft.TextStyle(color=ACCENT, weight=ft.FontWeight.W_600),
            unselected_label_text_style=ft.TextStyle(color=TEXT_MUTED),
        ),
        tab_bar_theme=ft.TabBarTheme(
            label_color=ACCENT,
            unselected_label_color=TEXT_MUTED,
            indicator_color=ACCENT,
            divider_color=BORDER,
        ),
        data_table_theme=ft.DataTableTheme(
            heading_row_color=SURFACE,
            data_row_color={
                ft.ControlState.HOVERED: SURFACE,
                ft.ControlState.DEFAULT: CANVAS,
            },
            heading_text_style=ft.TextStyle(color=TEXT_PRIMARY, weight=ft.FontWeight.BOLD),
            data_text_style=ft.TextStyle(color=TEXT_PRIMARY),
        ),
        input_decoration_theme=ft.InputDecorationTheme(
            border=ft.OutlineInputBorder(side=ft.BorderSide(color=BORDER)),
            label_style=ft.TextStyle(color=TEXT_MUTED),
            floating_label_style=ft.TextStyle(color=ACCENT, weight=ft.FontWeight.W_600),
            hint_style=ft.TextStyle(color=TEXT_MUTED),
            helper_style=ft.TextStyle(color=TEXT_MUTED),
            error_style=ft.TextStyle(color=ON_ERROR_SURFACE),
            prefix_icon_color=TEXT_MUTED,
            suffix_icon_color=TEXT_MUTED,
            filled=True,
            fill_color=CANVAS,
        ),
        dropdown_theme=ft.DropdownTheme(
            text_style=ft.TextStyle(color=TEXT_PRIMARY),
            menu_style=ft.MenuStyle(bgcolor=SURFACE, side=ft.BorderSide(color=BORDER)),
        ),
        text_field_theme=ft.TextFieldTheme(text_style=ft.TextStyle(color=TEXT_PRIMARY)),
        button_theme=ft.ButtonTheme(
            style=ft.ButtonStyle(
                color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: TEXT_PRIMARY},
                bgcolor={ft.ControlState.DISABLED: SURFACE, ft.ControlState.DEFAULT: BORDER},
                icon_color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: TEXT_PRIMARY},
            )
        ),
        text_button_theme=ft.TextButtonTheme(
            style=ft.ButtonStyle(
                color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: ACCENT},
                icon_color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: ACCENT},
            )
        ),
        icon_button_theme=ft.IconButtonTheme(
            style=ft.ButtonStyle(
                color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: TEXT_PRIMARY},
                icon_color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: TEXT_PRIMARY},
            )
        ),
        dialog_theme=ft.DialogTheme(
            bgcolor=SURFACE,
            title_text_style=ft.TextStyle(color=TEXT_PRIMARY, size=20, weight=ft.FontWeight.BOLD),
            content_text_style=ft.TextStyle(color=TEXT_PRIMARY),
            icon_color=ACCENT,
        ),
        snackbar_theme=ft.SnackBarTheme(
            bgcolor=SURFACE,
            content_text_style=ft.TextStyle(color=TEXT_PRIMARY, weight=ft.FontWeight.W_500),
            action_text_color=ACCENT,
            close_icon_color=TEXT_PRIMARY,
        ),
        list_tile_theme=ft.ListTileTheme(
            text_color=TEXT_PRIMARY,
            icon_color=ACCENT,
            subtitle_text_style=ft.TextStyle(color=TEXT_MUTED),
            selected_color=ACCENT,
            selected_tile_color=INFO_SURFACE,
        ),
        tooltip_theme=ft.TooltipTheme(text_style=ft.TextStyle(color=BACKGROUND, size=12)),
        color_scheme=ft.ColorScheme(
            primary=ACCENT,
            on_primary=BACKGROUND,
            primary_container=INFO_SURFACE,
            on_primary_container=TEXT_PRIMARY,
            secondary="#38BDF8",
            on_secondary=BACKGROUND,
            secondary_container=INFO_SURFACE,
            on_secondary_container=TEXT_PRIMARY,
            tertiary=SUCCESS,
            on_tertiary=BACKGROUND,
            tertiary_container=SUCCESS_SURFACE,
            on_tertiary_container=ON_SUCCESS_SURFACE,
            error=ERROR,
            on_error=BACKGROUND,
            error_container=ERROR_SURFACE,
            on_error_container=ON_ERROR_SURFACE,
            surface=SURFACE,
            on_surface=TEXT_PRIMARY,
            on_surface_variant=TEXT_MUTED,
            outline="#475569",
            outline_variant=BORDER,
            surface_container_lowest=CANVAS,
            surface_container_low=BACKGROUND,
            surface_container=SURFACE,
            surface_container_high=BORDER,
            surface_container_highest="#475569",
            surface_dim=CANVAS,
            surface_bright="#334155",
            surface_tint=ACCENT,
            inverse_surface=TEXT_PRIMARY,
            on_inverse_surface=BACKGROUND,
            inverse_primary=INFO_SURFACE,
            shadow="#000000",
            scrim="#000000",
        ),
    )


def action_button(
    label: str,
    *,
    icon: ft.IconData | None = None,
    bgcolor: str = ACCENT,
    color: str | None = None,
    on_click: Callable[..., Any] | None = None,
    disabled: bool = False,
    visible: bool = True,
    expand: bool | int | None = None,
    width: int | float | None = None,
) -> ft.Button:
    """Create a Material 3 button with guaranteed foreground contrast in enabled and disabled states."""
    fg = color or contrast_foreground(bgcolor)
    return ft.Button(
        content=label,
        icon=icon,
        bgcolor=bgcolor,
        color=fg,
        icon_color=fg,
        style=ft.ButtonStyle(
            bgcolor={ft.ControlState.DISABLED: SURFACE, ft.ControlState.DEFAULT: bgcolor},
            color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: fg},
            icon_color={ft.ControlState.DISABLED: TEXT_MUTED, ft.ControlState.DEFAULT: fg},
        ),
        on_click=on_click,
        disabled=disabled,
        visible=visible,
        expand=expand,
        width=width,
    )


def show_snackbar(page: ft.Page, message: str, variant: str = "success") -> None:
    """Display a high-contrast Material 3 SnackBar via the active page dialog stack."""
    palette = {
        "success": (SUCCESS_SURFACE, SUCCESS, ft.Icons.CHECK_CIRCLE),
        "error": (ERROR_SURFACE, ERROR, ft.Icons.ERROR_OUTLINE),
        "warning": (WARNING_SURFACE, WARNING, ft.Icons.WARNING_AMBER),
        "info": (INFO_SURFACE, ACCENT, ft.Icons.INFO_OUTLINE),
    }
    bg, accent, icon_name = palette.get(variant, palette["info"])
    snack = ft.SnackBar(
        bgcolor=bg,
        show_close_icon=True,
        close_icon_color=TEXT_PRIMARY,
        content=ft.Row(
            [
                ft.Icon(icon_name, color=accent, size=18),
                ft.Text(message, color=TEXT_PRIMARY, weight=ft.FontWeight.W_500, expand=True),
            ],
            spacing=8,
        ),
    )
    page.show_dialog(snack)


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
                bgcolor=ft.Colors.with_opacity(0.16, accent_color),
                alignment=ft.Alignment(0, 0),
                content=ft.Text(icon, size=20, weight=ft.FontWeight.BOLD, color=accent_color),
            ),
            ft.Column([
                ft.Text(title.upper(), size=11, weight=ft.FontWeight.W_600, color=TEXT_MUTED),
                ft.Text(value, size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
            ], spacing=3, expand=True),
        ], spacing=14),
    )


def status_badge(status: str) -> ft.Container:
    """Create a status badge with the Fitnex Active/Frozen/Expired palette."""
    normalized = status.strip().title()
    palette = {
        "Active": (SUCCESS, SUCCESS_SURFACE),
        "Frozen": (WARNING, WARNING_SURFACE),
        "Expired": (ERROR, ERROR_SURFACE),
    }
    foreground, background = palette.get(normalized, (TEXT_MUTED, BORDER))
    return ft.Container(
        bgcolor=background,
        border=ft.Border.all(1, foreground),
        border_radius=999,
        padding=ft.Padding.symmetric(horizontal=10, vertical=5),
        content=ft.Text(normalized, size=11, weight=ft.FontWeight.BOLD, color=foreground),
    )


__all__ = [
    "BACKGROUND",
    "SURFACE",
    "BORDER",
    "ACCENT",
    "SUCCESS",
    "ERROR",
    "ERROR_BANNER",
    "WARNING",
    "TEXT_PRIMARY",
    "TEXT_MUTED",
    "CANVAS",
    "INFO_SURFACE",
    "SUCCESS_SURFACE",
    "WARNING_SURFACE",
    "ERROR_SURFACE",
    "ON_SUCCESS_SURFACE",
    "ON_WARNING_SURFACE",
    "ON_ERROR_SURFACE",
    "contrast_foreground",
    "fitnex_theme",
    "action_button",
    "show_snackbar",
    "metric_card",
    "status_badge",
]
