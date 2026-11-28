"""Reusable small widgets: buttons, status pill."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton

from frontend.ui import palette
from frontend.ui.icons import make_icon
from frontend.ui.theme import repolish

__all__ = ["StatusPill", "icon_button", "make_button"]


def make_button(
    text: str,
    *,
    role: str | None = None,
    icon: QIcon | None = None,
    tooltip: str = "",
) -> QPushButton:
    button = QPushButton(text)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    if role:
        button.setProperty("role", role)
    if icon is not None:
        button.setIcon(icon)
        button.setIconSize(QSize(13, 13))
    if tooltip:
        button.setToolTip(tooltip)
    return button


def icon_button(name: str, tooltip: str, *, size: int = 26, color: str = palette.TEXT_MUTED) -> QToolButton:
    button = QToolButton()
    button.setIcon(make_icon(name, color, 14))
    button.setIconSize(QSize(14, 14))
    button.setFixedSize(size, size)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setToolTip(tooltip)
    button.setAutoRaise(True)
    return button


class StatusPill(QFrame):
    """Compact state indicator (``idle``, ``running``, ``success``, ``error``, ``warning``)."""

    def __init__(self, state: str = "idle", text: str = "Bereit", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("StatusPill")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 12, 4)
        layout.setSpacing(6)
        self._dot = QLabel("●")
        self._dot.setObjectName("PillDot")
        self._label = QLabel(text)
        self._label.setObjectName("PillText")
        layout.addWidget(self._dot)
        layout.addWidget(self._label)
        self.set_state(state, text)

    def set_state(self, state: str, text: str | None = None) -> None:
        if text is not None:
            self._label.setText(text)
        if self.property("state") != state:
            self.setProperty("state", state)
            repolish(self)
