"""Animated, self-dismissing notifications stacked in the lower right corner."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from frontend.ui import palette
from frontend.ui.icons import make_icon
from frontend.ui.widgets.common import icon_button

__all__ = ["Toast", "ToastManager"]

_KIND_ICON = {"success": "check", "error": "alert", "warning": "alert", "info": "dot"}
_KIND_COLOR = {
    "success": palette.SUCCESS,
    "error": palette.DANGER,
    "warning": palette.WARNING,
    "info": palette.ACCENT,
}
_KIND_TIMEOUT = {"success": 4800, "info": 4200, "warning": 6000, "error": 7200}


class Toast(QFrame):
    dismissed = Signal(object)

    def __init__(self, kind: str, title: str, message: str, timeout_ms: int, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty("kind", kind)
        self.setFixedWidth(372)
        self._closing = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 10, 12)
        layout.setSpacing(11)

        icon = QLabel()
        icon.setPixmap(make_icon(_KIND_ICON.get(kind, "dot"), _KIND_COLOR.get(kind, palette.ACCENT), 18).pixmap(18, 18))
        icon.setFixedSize(18, 18)
        icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(3)
        title_label = QLabel(title)
        title_label.setObjectName("ToastTitle")
        title_label.setWordWrap(True)
        text_box.addWidget(title_label)
        if message:
            message_label = QLabel(message)
            message_label.setObjectName("ToastMessage")
            message_label.setWordWrap(True)
            text_box.addWidget(message_label)
        layout.addLayout(text_box, 1)

        close_button = icon_button("close", "Benachrichtigung schließen", size=22)
        layout.addWidget(close_button, 0, Qt.AlignmentFlag.AlignTop)
        close_button.clicked.connect(self.dismiss)

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(160)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.start()

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(timeout_ms)
        self._timer.timeout.connect(self.dismiss)
        self._timer.start()

        self.adjustSize()

    def is_closing(self) -> bool:
        return self._closing

    def dismiss(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        self._fade.stop()
        self._fade.setDuration(150)
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self._finish)
        self._fade.start()

    def _finish(self) -> None:
        self.dismissed.emit(self)
        self.hide()
        self.deleteLater()


class ToastManager(QObject):
    """Owns the visible toasts of one host widget and keeps them stacked."""

    MAX_VISIBLE = 3
    RIGHT_MARGIN = 24
    BOTTOM_MARGIN = 64
    GAP = 10

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self._host = host
        self._toasts: list[Toast] = []
        host.installEventFilter(self)

    def show(self, kind: str, title: str, message: str = "") -> Toast:
        toast = Toast(kind, title, message, _KIND_TIMEOUT.get(kind, 4800), self._host)
        toast.dismissed.connect(self._remove)
        self._toasts.append(toast)
        visible = [item for item in self._toasts if not item.is_closing()]
        for stale in visible[: max(0, len(visible) - self.MAX_VISIBLE)]:
            stale.dismiss()
        toast.show()
        toast.raise_()
        self._reposition()
        return toast

    def clear(self) -> None:
        for toast in list(self._toasts):
            toast.dismiss()

    def _remove(self, toast: Toast) -> None:
        if toast in self._toasts:
            self._toasts.remove(toast)
        self._reposition()

    def _reposition(self) -> None:
        bottom = self._host.height() - self.BOTTOM_MARGIN
        for toast in reversed(self._toasts):
            if toast.isHidden():
                continue
            toast.adjustSize()
            toast.move(
                max(16, self._host.width() - toast.width() - self.RIGHT_MARGIN),
                max(16, bottom - toast.height()),
            )
            bottom -= toast.height() + self.GAP

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt naming
        if watched is self._host and event.type() == QEvent.Type.Resize:
            self._reposition()
        return super().eventFilter(watched, event)
