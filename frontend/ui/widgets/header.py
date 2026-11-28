"""Top bar: brand, document state, run controls."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from frontend.ui import palette
from frontend.ui.icons import make_icon
from frontend.ui.widgets.common import StatusPill, make_button

__all__ = ["Header"]


class Header(QFrame):
    new_requested = Signal()
    open_requested = Signal()
    save_requested = Signal()
    run_requested = Signal()
    stop_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Header")
        self.setFixedHeight(70)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(22, 12, 20, 12)
        layout.setSpacing(14)

        brand = QWidget()
        brand_layout = QHBoxLayout(brand)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(0)
        brand_main = QLabel("MACRO")
        brand_main.setObjectName("Brand")
        brand_accent = QLabel("FLOW")
        brand_accent.setObjectName("BrandAccent")
        for label in (brand_main, brand_accent):
            font = label.font()
            font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.4)
            label.setFont(font)
        brand_layout.addWidget(brand_main)
        brand_layout.addWidget(brand_accent)
        layout.addWidget(brand)

        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setFixedSize(1, 28)
        layout.addWidget(divider)

        title_box = QWidget()
        title_layout = QVBoxLayout(title_box)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        self._title = QLabel("Neuer Workflow")
        self._title.setObjectName("HeaderTitle")
        self._subtitle = QLabel("Noch nicht gespeichert")
        self._subtitle.setObjectName("HeaderHint")
        title_layout.addWidget(self._title)
        title_layout.addWidget(self._subtitle)
        layout.addWidget(title_box)

        self._dirty = QLabel("●")
        self._dirty.setObjectName("DirtyIndicator")
        self._dirty.setToolTip("Ungespeicherte Änderungen")
        self._dirty.setVisible(False)
        layout.addWidget(self._dirty, 0, Qt.AlignmentFlag.AlignVCenter)

        layout.addStretch(1)

        self.status = StatusPill("idle", "Bereit")
        layout.addWidget(self.status)

        self.new_button = make_button("Neu", role="ghost", tooltip="Neuer Workflow (Strg+N)")
        self.open_button = make_button("Laden", role="ghost", tooltip="Workflow laden (Strg+O)")
        self.save_button = make_button("Speichern", role="ghost", tooltip="Workflow speichern (Strg+S)")
        self.run_button = make_button(
            "Start",
            role="primary",
            icon=make_icon("play", "#E2F0F8", 13),
            tooltip="Workflow starten (Strg+R)",
        )
        self.stop_button = make_button(
            "Stopp",
            role="danger",
            icon=make_icon("stop", palette.DANGER, 13),
            tooltip="Laufenden Workflow stoppen (Strg+.)",
        )
        self.run_button.setIconSize(QSize(13, 13))
        self.stop_button.setIconSize(QSize(13, 13))
        self.stop_button.setEnabled(False)

        for button in (self.new_button, self.open_button, self.save_button, self.run_button, self.stop_button):
            button.setMinimumHeight(30)
            layout.addWidget(button)

        self.new_button.clicked.connect(self.new_requested)
        self.open_button.clicked.connect(self.open_requested)
        self.save_button.clicked.connect(self.save_requested)
        self.run_button.clicked.connect(self.run_requested)
        self.stop_button.clicked.connect(self.stop_requested)

    # ------------------------------------------------------------------ state
    def set_workflow(self, name: str, path: Path | None, dirty: bool) -> None:
        self._title.setText(name.strip() or "Unbenannter Workflow")
        parts = [path.name] if path is not None else ["Noch nicht gespeichert"]
        if dirty:
            parts.append("ungespeicherte Änderungen")
        self._subtitle.setText(" · ".join(parts))
        self._subtitle.setToolTip(str(path) if path is not None else "")
        self._dirty.setVisible(dirty)

    def set_state(self, state: str, text: str) -> None:
        self.status.set_state(state, text)

    def set_running(self, running: bool) -> None:
        for button in (self.new_button, self.open_button, self.save_button):
            button.setEnabled(not running)
        self.run_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        if not running:
            self.stop_button.setText("Stopp")

    def set_stopping(self) -> None:
        self.stop_button.setEnabled(False)
        self.stop_button.setText("Stopp…")
