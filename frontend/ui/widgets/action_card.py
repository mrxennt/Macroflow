"""Editor building blocks: action card, connector and empty state."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from frontend.core.models import Action
from frontend.ui import palette
from frontend.ui.icons import make_badge, make_icon
from frontend.ui.theme import repolish
from frontend.ui.widgets.common import icon_button

__all__ = ["ActionCard", "Connector", "EmptyState"]


class ActionCard(QFrame):
    """One step in the visual workflow editor."""

    clicked = Signal(str)
    move_requested = Signal(str, int)
    remove_requested = Signal(str)

    def __init__(self, action: Action, index: int, total: int, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ActionCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setProperty("selected", "false")
        self.setProperty("state", "idle")
        self.setProperty("hover", "false")
        self._action_id = action.id
        self._edit_enabled = True

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 12, 12)
        layout.setSpacing(12)

        self._index = QLabel(f"{index + 1:02d}")
        self._index.setObjectName("CardIndex")
        self._index.setFixedWidth(20)
        self._index.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._index, 0, Qt.AlignmentFlag.AlignVCenter)

        self._badge = QLabel()
        self._badge.setPixmap(make_badge(action.spec.icon, 38))
        self._badge.setFixedSize(38, 38)
        layout.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignVCenter)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(3)
        self._title = QLabel(action.spec.title)
        self._title.setObjectName("CardTitle")
        self._summary = QLabel(action.summary())
        self._summary.setObjectName("CardSummary")
        text_box.addWidget(self._title)
        text_box.addWidget(self._summary)
        layout.addLayout(text_box, 1)

        self._up = icon_button("chevron_up", "Nach oben verschieben")
        self._down = icon_button("chevron_down", "Nach unten verschieben")
        self._remove = icon_button("close", "Aktion entfernen", color=palette.TEXT_FAINT)
        controls = QWidget()
        controls_layout = QHBoxLayout(controls)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(2)
        for button in (self._up, self._down, self._remove):
            controls_layout.addWidget(button)
        layout.addWidget(controls, 0, Qt.AlignmentFlag.AlignVCenter)

        self._up.clicked.connect(lambda: self.move_requested.emit(self._action_id, -1))
        self._down.clicked.connect(lambda: self.move_requested.emit(self._action_id, 1))
        self._remove.clicked.connect(lambda: self.remove_requested.emit(self._action_id))
        self.setToolTip(f"Schritt {index + 1} von {total}")

    # ------------------------------------------------------------------ state
    def update_from(self, action: Action) -> None:
        if action.id != self._action_id:
            self._action_id = action.id
        self._title.setText(action.spec.title)
        self._summary.setText(action.summary())

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        repolish(self)

    def set_state(self, state: str) -> None:
        if self.property("state") != state:
            self.setProperty("state", state)
            repolish(self)

    def set_edit_enabled(self, enabled: bool) -> None:
        self._edit_enabled = enabled
        for button in (self._up, self._down, self._remove):
            button.setEnabled(enabled)

    # ------------------------------------------------------------------- input
    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt naming
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._action_id)
        super().mousePressEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.setProperty("hover", "true")
        repolish(self)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.setProperty("hover", "false")
        repolish(self)
        super().leaveEvent(event)


class Connector(QWidget):
    """Thin vertical link drawn between two action cards."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(22)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        x = self.width() / 2.0
        pen = QPen(QColor(palette.BORDER_STRONG))
        pen.setWidthF(1.3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(x, 2.0), QPointF(x, self.height() - 2.0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette.BORDER_SOFT))
        painter.drawEllipse(QPointF(x, self.height() / 2.0), 2.6, 2.6)


class EmptyState(QWidget):
    """Shown when the workflow has no actions yet."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 8, 16, 8)
        outer.setSpacing(0)

        box = QWidget()
        box.setMaximumWidth(340)
        inner = QVBoxLayout(box)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(10)
        inner.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        icon = QLabel()
        icon.setPixmap(make_icon("plus", palette.ACCENT, 26).pixmap(26, 26))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Noch keine Aktionen")
        title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel(
            "Wähle links einen Aktionsblock aus, um den Workflow aufzubauen. "
            "Aktionen werden von oben nach unten ausgeführt."
        )
        hint.setObjectName("EmptyHint")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        inner.addWidget(icon)
        inner.addWidget(title)
        inner.addWidget(hint)
        outer.addWidget(box, 0, Qt.AlignmentFlag.AlignHCenter)
