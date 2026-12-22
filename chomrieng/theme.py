from __future__ import annotations

import sys
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from .models import ThemeMode


@dataclass(frozen=True)
class Palette:
    is_dark: bool
    bg: str
    sidebar: str
    surface: str
    surface_elevated: str
    border: str
    primary: str
    primary_hover: str
    primary_dim: str
    mint: str
    amber: str
    danger: str
    text_primary: str
    text_secondary: str
    text_muted: str


DARK_PALETTE = Palette(
    is_dark=True,
    bg="#0D0D12",
    sidebar="#121219",
    surface="#171720",
    surface_elevated="#22222E",
    border="#2E2E3E",
    primary="#FF3B5C",
    primary_hover="#FF5470",
    primary_dim="#3A1620",
    mint="#2DD47E",
    amber="#FFB547",
    danger="#FF5E6C",
    text_primary="#F5F5FA",
    text_secondary="#9E9EB3",
    text_muted="#6B6B80",
)

LIGHT_PALETTE = Palette(
    is_dark=False,
    bg="#F6F7FB",
    sidebar="#EFEFF6",
    surface="#FFFFFF",
    surface_elevated="#ECEEF5",
    border="#DCDFE9",
    primary="#E62E50",
    primary_hover="#F24162",
    primary_dim="#FFE5EA",
    mint="#129958",
    amber="#C97A00",
    danger="#D93045",
    text_primary="#15151E",
    text_secondary="#595D70",
    text_muted="#8A8FA3",
)


def detect_system_dark() -> bool:
    """Detect OS Light/Dark mode reliably on Windows 10/11, macOS, and Linux."""
    app = QGuiApplication.instance()
    if app is not None:
        try:
            scheme = app.styleHints().colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return True
            if scheme == Qt.ColorScheme.Light:
                return False
        except Exception:
            pass

    if sys.platform == "win32":
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return int(value) == 0
        except Exception:
            pass
    return True


def resolve_palette(mode: ThemeMode) -> Palette:
    if mode == ThemeMode.DARK:
        return DARK_PALETTE
    if mode == ThemeMode.LIGHT:
        return LIGHT_PALETTE
    return DARK_PALETTE if detect_system_dark() else LIGHT_PALETTE


def build_stylesheet(p: Palette) -> str:
    return f"""
    QWidget {{
        font-family: "Khmer OS Battambang", "Noto Sans Khmer", "Leelawadee UI", "Segoe UI", "Sans Serif";
        font-size: 13px;
        color: {p.text_primary};
    }}
    QMainWindow, QDialog {{
        background-color: {p.bg};
    }}
    #CentralHost {{
        background-color: {p.bg};
    }}
    #Sidebar {{
        background-color: {p.sidebar};
        border-right: 1px solid {p.border};
    }}
    #BrandTitle {{
        font-size: 18px;
        font-weight: 700;
        color: {p.text_primary};
    }}
    #BrandSub {{
        font-size: 11px;
        color: {p.text_secondary};
    }}
    #PageTitle {{
        font-size: 22px;
        font-weight: 700;
        color: {p.text_primary};
    }}
    #SectionTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {p.primary};
    }}
    #MutedText {{
        color: {p.text_secondary};
        font-size: 12px;
    }}
    #NavButton {{
        background-color: transparent;
        color: {p.text_secondary};
        border: none;
        border-radius: 10px;
        padding: 10px 14px;
        text-align: left;
        font-size: 13.5px;
        font-weight: 600;
    }}
    #NavButton:hover {{
        background-color: {p.surface_elevated};
        color: {p.text_primary};
    }}
    #NavButton[active="true"] {{
        background-color: {p.primary_dim};
        color: {p.primary};
    }}
    #Card {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 14px;
    }}
    #CardHighlight {{
        background-color: {p.primary_dim};
        border: 1px solid {p.primary};
        border-radius: 14px;
    }}
    #MiniPlayer {{
        background-color: {p.surface_elevated};
        border-top: 1px solid {p.border};
    }}
    #SuggestionsBox {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 12px;
    }}
    #SuggestionBtn {{
        background-color: transparent;
        border: none;
        border-radius: 8px;
        padding: 8px 12px;
        text-align: left;
        color: {p.text_primary};
    }}
    #SuggestionBtn:hover {{
        background-color: {p.surface_elevated};
    }}
    QLineEdit {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        border-radius: 12px;
        padding: 10px 14px;
        color: {p.text_primary};
        selection-background-color: {p.primary};
    }}
    QLineEdit:focus {{
        border: 1.5px solid {p.primary};
    }}
    QPushButton#PrimaryBtn {{
        background-color: {p.primary};
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        padding: 9px 18px;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {p.primary_hover};
    }}
    QPushButton#PrimaryBtn:disabled {{
        background-color: {p.surface_elevated};
        color: {p.text_muted};
    }}
    QPushButton#SecondaryBtn {{
        background-color: {p.surface_elevated};
        color: {p.text_primary};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 8px 14px;
        font-weight: 600;
    }}
    QPushButton#SecondaryBtn:hover {{
        border-color: {p.primary};
    }}
    QPushButton#DangerBtn {{
        background-color: transparent;
        color: {p.danger};
        border: 1px solid {p.danger};
        border-radius: 10px;
        padding: 6px 12px;
        font-weight: 600;
    }}
    QPushButton#ChipBtn {{
        background-color: {p.surface};
        color: {p.text_secondary};
        border: 1px solid {p.border};
        border-radius: 16px;
        padding: 6px 14px;
        font-weight: 600;
    }}
    QPushButton#ChipBtn:checked {{
        background-color: {p.primary_dim};
        color: {p.primary};
        border-color: {p.primary};
    }}
    QComboBox {{
        background-color: {p.surface_elevated};
        border: 1px solid {p.border};
        border-radius: 10px;
        padding: 7px 12px;
        color: {p.text_primary};
    }}
    QComboBox QAbstractItemView {{
        background-color: {p.surface};
        border: 1px solid {p.border};
        selection-background-color: {p.primary_dim};
        selection-color: {p.primary};
    }}
    QCheckBox {{
        spacing: 8px;
        color: {p.text_primary};
    }}
    QProgressBar {{
        background-color: {p.surface_elevated};
        border: none;
        border-radius: 4px;
        height: 8px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background-color: {p.primary};
        border-radius: 4px;
    }}
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {p.border};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QSlider::groove:horizontal {{
        height: 4px;
        background: {p.border};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {p.primary};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        width: 12px;
        height: 12px;
        margin: -4px 0;
        border-radius: 6px;
        background: {p.primary};
    }}
    #Badge {{
        background-color: {p.primary_dim};
        color: {p.primary};
        border-radius: 6px;
        padding: 2px 7px;
        font-size: 11px;
        font-weight: 700;
    }}
    #BadgeMint {{
        background-color: transparent;
        color: {p.mint};
        border: 1px solid {p.mint};
        border-radius: 6px;
        padding: 2px 7px;
        font-size: 11px;
        font-weight: 700;
    }}
    #BadgeAmber {{
        background-color: transparent;
        color: {p.amber};
        border: 1px solid {p.amber};
        border-radius: 6px;
        padding: 2px 7px;
        font-size: 11px;
        font-weight: 700;
    }}
    #ToastLabel {{
        background-color: {p.surface_elevated};
        color: {p.text_primary};
        border: 1px solid {p.primary};
        border-radius: 10px;
        padding: 8px 14px;
        font-weight: 600;
    }}
    """
