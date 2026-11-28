"""Application theme: Fusion base style, dark palette and the QSS sheet."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from frontend.ui import palette

__all__ = ["STYLE_PATH", "apply_theme", "load_stylesheet", "repolish"]

STYLE_PATH = Path(__file__).resolve().parent.parent / "resources" / "styles" / "macroflow.qss"

_FONT_CANDIDATES = ("Segoe UI", "Inter", "IBM Plex Sans", "Noto Sans", "DejaVu Sans")


def load_stylesheet() -> str:
    try:
        return STYLE_PATH.read_text(encoding="utf-8")
    except OSError:
        # A missing stylesheet must not stop the app from starting.
        return ""


def _pick_font() -> QFont:
    available = set(QFontDatabase.families())
    for family in _FONT_CANDIDATES:
        if family in available:
            font = QFont(family)
            break
    else:
        font = QFont()
    font.setPointSizeF(9.5)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    return font


def _build_palette() -> QPalette:
    result = QPalette()
    result.setColor(QPalette.ColorRole.Window, QColor(palette.BG))
    result.setColor(QPalette.ColorRole.WindowText, QColor(palette.TEXT))
    result.setColor(QPalette.ColorRole.Base, QColor("#13161A"))
    result.setColor(QPalette.ColorRole.AlternateBase, QColor(palette.SURFACE))
    result.setColor(QPalette.ColorRole.Text, QColor(palette.TEXT))
    result.setColor(QPalette.ColorRole.Button, QColor(palette.SURFACE_RAISED))
    result.setColor(QPalette.ColorRole.ButtonText, QColor(palette.TEXT))
    result.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    result.setColor(QPalette.ColorRole.Highlight, QColor("#2F4F63"))
    result.setColor(QPalette.ColorRole.HighlightedText, QColor("#F2F6FA"))
    result.setColor(QPalette.ColorRole.ToolTipBase, QColor("#1E242C"))
    result.setColor(QPalette.ColorRole.ToolTipText, QColor(palette.TEXT))
    result.setColor(QPalette.ColorRole.PlaceholderText, QColor("#5A6270"))
    result.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#5C6472"))
    result.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#5C6472"))
    result.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#5C6472"))
    return result


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.setFont(_pick_font())
    app.setPalette(_build_palette())
    app.setStyleSheet(load_stylesheet())


def repolish(widget: QWidget) -> None:
    """Re-evaluate QSS after a dynamic property changed."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()
