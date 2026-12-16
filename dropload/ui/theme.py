"""Temas visuales de DropLoad.

Acento azul cobalto sobre azul nocturno en modo oscuro y sobre gris azulado muy
claro en modo claro. La barra lateral es más oscura que el lienzo para separar
navegación y estado del área de trabajo.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Palette:
    name: str
    background: str
    sidebar: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    border_soft: str
    text: str
    text_secondary: str
    muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_text: str
    danger: str
    danger_bg: str
    success: str
    success_bg: str
    warning: str
    warning_bg: str
    track: str


DARK = Palette(
    name="dark",
    background="#0a0d16",
    sidebar="#0d111c",
    surface="#121726",
    surface_alt="#181f31",
    surface_hover="#1f293d",
    border="#283350",
    border_soft="#1d2537",
    text="#e9eefc",
    text_secondary="#98a4c0",
    muted="#69769a",
    accent="#5b8cff",
    accent_hover="#7aa3ff",
    accent_soft="#16244a",
    accent_text="#ffffff",
    danger="#ff6b7a",
    danger_bg="#2c1520",
    success="#43d9a3",
    success_bg="#0f2c25",
    warning="#f7c860",
    warning_bg="#2d2510",
    track="#222c44",
)

LIGHT = Palette(
    name="light",
    background="#f4f6fc",
    sidebar="#ffffff",
    surface="#ffffff",
    surface_alt="#eef2fb",
    surface_hover="#e3e9f7",
    border="#d7def0",
    border_soft="#e7ecf8",
    text="#121a2c",
    text_secondary="#54617d",
    muted="#8894ad",
    accent="#2f5fe0",
    accent_hover="#234fc4",
    accent_soft="#e3ebff",
    accent_text="#ffffff",
    danger="#d63a4f",
    danger_bg="#fdeef0",
    success="#12855f",
    success_bg="#e6f7f0",
    warning="#a8710f",
    warning_bg="#fdf4df",
    track="#e2e8f6",
)

PALETTES = {"dark": DARK, "light": LIGHT}


def stylesheet(palette: Palette, check_icon: str = "", font_scale: float = 1.0) -> str:
    """Hoja de estilos completa; *check_icon* es la marca de las casillas."""
    check_rule = f'image: url("{check_icon}");' if check_icon else ""
    base = 13.0 * font_scale
    small = 11.0 * font_scale
    return """
    QMainWindow, QDialog {{
        background-color: {background};
    }}
    QWidget {{
        color: {text};
        font-family: 'Segoe UI Variable Display', 'Segoe UI Variable', 'Segoe UI', sans-serif;
        font-size: {base}px;
    }}
    QLabel {{
        background: transparent;
    }}
    QFrame#Sidebar {{
        background-color: {sidebar};
        border: none;
        border-right: 1px solid {border_soft};
    }}
    QLabel#Brand {{
        font-size: 15px;
        font-weight: 700;
        letter-spacing: -0.2px;
    }}
    QLabel#BrandSub {{
        color: {muted};
        font-size: 10px;
        letter-spacing: 0.5px;
    }}
    QLabel#Title {{
        font-size: 20px;
        font-weight: 700;
        letter-spacing: -0.3px;
    }}
    QLabel#Subtitle {{
        color: {text_secondary};
        font-size: 11px;
    }}
    QLabel#PageTitle {{
        font-size: 23px;
        font-weight: 700;
        letter-spacing: -0.4px;
    }}
    QLabel#PageSubtitle {{
        color: {text_secondary};
        font-size: 12px;
    }}
    QLabel#Section {{
        color: {muted};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.3px;
    }}
    QLabel#Subtle {{
        color: {text_secondary};
        font-size: 11px;
    }}
    QLabel#Muted {{
        color: {muted};
        font-size: 11px;
    }}
    QLabel#MetricTitle {{
        color: {muted};
        font-size: 9px;
        font-weight: 700;
        letter-spacing: 1.2px;
    }}
    QLabel#MetricValue {{
        font-size: 21px;
        font-weight: 700;
        letter-spacing: -0.4px;
    }}
    QLabel#MetricSub {{
        color: {text_secondary};
        font-size: 10px;
    }}
    QLabel#Pill {{
        background-color: {accent_soft};
        color: {accent};
        border: 1px solid {border};
        border-radius: 7px;
        padding: 2px 7px;
        font-size: 10px;
        font-weight: 700;
    }}
    QLabel#Badge {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 6px;
        padding: 3px 8px;
        color: {text_secondary};
        font-size: 10px;
        font-weight: 600;
    }}
    QLabel#BadgeOk {{
        background-color: {success_bg};
        border: 1px solid {success};
        border-radius: 6px;
        padding: 3px 8px;
        color: {success};
        font-size: 10px;
        font-weight: 700;
    }}
    QLabel#BadgeWarn {{
        background-color: {warning_bg};
        border: 1px solid {warning};
        border-radius: 6px;
        padding: 3px 8px;
        color: {warning};
        font-size: 10px;
        font-weight: 700;
    }}
    QFrame#Card {{
        background-color: {surface};
        border: 1px solid {border_soft};
        border-radius: 13px;
    }}
    QFrame#Preview {{
        background-color: {surface};
        border: 1px solid {border_soft};
        border-radius: 13px;
    }}
    QFrame#Divider {{
        background-color: {border_soft};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}
    QFrame#FolderField {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 9px;
    }}
    QFrame#FolderField:hover {{
        border-color: {accent};
    }}
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QWidget#ScrollBody {{
        background: transparent;
    }}
    QFrame#SearchBar {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 10px;
    }}
    QFrame#SearchBar:hover {{
        border-color: {border};
    }}
    QLabel#Thumb {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 9px;
        color: {muted};
        font-size: 10px;
    }}
    QFrame#LogPanel {{
        background-color: {surface};
        border: 1px solid {border_soft};
        border-radius: 11px;
    }}
    QLineEdit#SearchInput {{
        background-color: transparent;
        border: none;
        padding: 4px 10px;
        font-size: 13px;
        selection-background-color: {accent};
        selection-color: {accent_text};
    }}
    QLineEdit {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 8px;
        padding: 7px 10px;
        selection-background-color: {accent};
        selection-color: {accent_text};
    }}
    QLineEdit:focus {{
        border: 1px solid {accent};
    }}
    QComboBox {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 8px;
        padding: 7px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QComboBox:hover {{
        border-color: {border};
    }}
    QComboBox:focus {{
        border-color: {accent};
    }}
    QComboBox:disabled {{
        color: {muted};
        background-color: {surface};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {surface};
        color: {text};
        border: 1px solid {border};
        border-radius: 8px;
        selection-background-color: {accent_soft};
        selection-color: {text};
        padding: 4px;
        outline: none;
    }}
    QPushButton {{
        background-color: {surface_alt};
        color: {text};
        border: 1px solid {border};
        border-radius: 8px;
        padding: 8px 14px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {surface_hover};
        border-color: {muted};
    }}
    QPushButton:pressed {{
        background-color: {surface};
    }}
    QPushButton:disabled {{
        color: {muted};
        background-color: {surface};
        border-color: {border_soft};
    }}
    QPushButton#Primary {{
        background-color: {accent};
        border: 1px solid {accent};
        color: {accent_text};
        font-weight: 700;
        padding: 9px 18px;
    }}
    QPushButton#Primary:hover {{
        background-color: {accent_hover};
        border-color: {accent_hover};
    }}
    QPushButton#Primary:disabled {{
        background-color: {surface_alt};
        border-color: {border_soft};
        color: {muted};
    }}
    QPushButton#Ghost {{
        background-color: transparent;
        border: 1px solid transparent;
        color: {text_secondary};
        font-weight: 500;
        padding: 7px 10px;
    }}
    QPushButton#Ghost:hover {{
        color: {text};
        background-color: {surface_alt};
        border-color: {border_soft};
    }}
    QPushButton#IconButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 4px;
    }}
    QPushButton#IconButton:hover {{
        background-color: {surface_alt};
        border-color: {border_soft};
    }}
    QPushButton#Danger {{
        background-color: transparent;
        border: 1px solid {danger};
        color: {danger};
        font-weight: 600;
    }}
    QPushButton#Danger:hover {{
        background-color: {danger};
        color: #ffffff;
    }}
    QPushButton#NavButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 9px;
        color: {text_secondary};
        text-align: left;
        padding: 9px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#NavButton:hover {{
        background-color: {surface_alt};
        color: {text};
    }}
    QPushButton#NavButton:checked {{
        background-color: {accent_soft};
        border: 1px solid {accent};
        color: {text};
    }}
    QTableWidget {{
        background-color: transparent;
        border: none;
        gridline-color: transparent;
        selection-background-color: {surface_alt};
        selection-color: {text};
        outline: none;
    }}
    QTableWidget::item {{
        padding: 4px 8px;
        border: none;
    }}
    QTableWidget::item:hover {{
        background-color: {surface_alt};
    }}
    QHeaderView {{
        background-color: transparent;
    }}
    QHeaderView::section {{
        background-color: transparent;
        color: {muted};
        border: none;
        border-bottom: 1px solid {border_soft};
        padding: 8px 8px;
        font-weight: 700;
        font-size: 9px;
        letter-spacing: 1.1px;
    }}
    QTableCornerButton::section {{
        background-color: transparent;
        border: none;
    }}
    QProgressBar {{
        background-color: {track};
        border: none;
        border-radius: 3px;
        min-height: 6px;
        max-height: 6px;
        text-align: center;
        color: transparent;
    }}
    QProgressBar::chunk {{
        background-color: {accent};
        border-radius: 3px;
    }}
    QCheckBox {{
        color: {text_secondary};
        spacing: 8px;
        font-size: 12px;
    }}
    QCheckBox::indicator, QTableWidget::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1px solid {border};
        background-color: {surface_alt};
    }}
    QCheckBox::indicator:hover {{
        border-color: {accent};
    }}
    QCheckBox::indicator:checked {{
        background-color: {accent};
        border-color: {accent};
        {check_rule}
    }}
    QPlainTextEdit {{
        background-color: {surface};
        color: {text_secondary};
        border: 1px solid {border_soft};
        border-radius: 9px;
        padding: 7px 9px;
    }}
    QPlainTextEdit#Log {{
        background-color: transparent;
        border: none;
        color: {muted};
        font-family: 'Cascadia Mono', 'Consolas', monospace;
        font-size: 10px;
        padding: 0px;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 1px;
    }}
    QScrollBar::handle:vertical {{
        background: {border};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
    }}
    QScrollBar::handle:horizontal {{
        background: {border};
        border-radius: 4px;
        min-width: 28px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}
    QToolTip {{
        background-color: {surface};
        color: {text};
        border: 1px solid {border};
        padding: 5px 8px;
        border-radius: 6px;
        font-size: 11px;
    }}
    QStackedWidget {{
        background-color: {background};
    }}
    QSpinBox, QDoubleSpinBox {{
        background-color: {surface_alt};
        border: 1px solid {border_soft};
        border-radius: 8px;
        padding: 6px 8px;
    }}
    QStatusBar {{
        color: {text_secondary};
        background-color: {background};
    }}
    """.format(check_rule=check_rule, base=base, small=small, **palette.__dict__)


def resolve_theme(name: str) -> Palette:
    """Resuelve 'system' según la preferencia del sistema operativo."""
    if name == "light":
        return LIGHT
    if name == "dark":
        return DARK
    try:
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QApplication

        instance = QApplication.instance()
        hints = instance.styleHints() if instance is not None else None
        if hints is not None and hints.colorScheme() == Qt.ColorScheme.Light:
            return LIGHT
    except Exception:  # noqa: BLE001 - ante cualquier duda, oscuro
        pass
    return DARK


def palette_for(name: str) -> Palette:
    return PALETTES.get(name, DARK)
