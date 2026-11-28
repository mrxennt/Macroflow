"""Left sidebar: the palette of available action blocks."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from frontend.core.models import ActionType
from frontend.ui.icons import make_badge, make_icon
from frontend.ui.theme import repolish

__all__ = ["ActionLibrary", "LibraryTile"]


class LibraryTile(QFrame):
    """Clickable action block in the library."""

    clicked = Signal()

    def __init__(self, action_type: ActionType, parent=None) -> None:
        super().__init__(parent)
        spec = action_type.spec
        self.action_type = action_type
        self.setObjectName("LibraryTile")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty("hover", "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"„{spec.title}“ zum Workflow hinzufügen")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 11, 12, 11)
        layout.setSpacing(10)

        badge = QLabel()
        badge.setPixmap(make_badge(spec.icon, 34))
        badge.setFixedSize(34, 34)
        layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(2)
        title = QLabel(spec.title)
        title.setObjectName("TileTitle")
        subtitle = QLabel(spec.subtitle)
        subtitle.setObjectName("TileSubtitle")
        subtitle.setWordWrap(True)
        text_box.addWidget(title)
        text_box.addWidget(subtitle)
        layout.addLayout(text_box, 1)

        plus = QLabel()
        plus.setPixmap(make_icon("plus", "#5F6875", 14).pixmap(14, 14))
        plus.setFixedSize(14, 14)
        layout.addWidget(plus, 0, Qt.AlignmentFlag.AlignVCenter)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.setProperty("hover", "true")
        repolish(self)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.setProperty("hover", "false")
        repolish(self)
        super().leaveEvent(event)


class ActionLibrary(QFrame):
    """Sidebar listing every supported action type."""

    add_requested = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumWidth(236)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(9)

        title = QLabel("AKTIONEN")
        title.setObjectName("PanelTitle")
        layout.addWidget(title)

        hint = QLabel("Klicke einen Block, um ihn dem Workflow hinzuzufügen.")
        hint.setObjectName("PanelHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addSpacing(4)

        self._tiles: list[LibraryTile] = []
        for action_type in ActionType:
            tile = LibraryTile(action_type)
            tile.clicked.connect(lambda _checked=False, kind=action_type: self.add_requested.emit(kind))
            layout.addWidget(tile)
            self._tiles.append(tile)

        layout.addStretch(1)

        footer = QLabel("Reihenfolge: von oben nach unten.")
        footer.setObjectName("PanelHint")
        footer.setWordWrap(True)
        layout.addWidget(footer)

    def set_edit_enabled(self, enabled: bool) -> None:
        self.setEnabled(enabled)
