"""Centre panel: the visual workflow editor."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from frontend.core.models import Workflow
from frontend.ui.widgets.action_card import ActionCard, Connector, EmptyState

__all__ = ["WorkflowCanvas"]


class WorkflowCanvas(QFrame):
    """Vertical sequence of action cards with add/remove/reorder state."""

    action_selected = Signal(str)
    move_requested = Signal(str, int)
    remove_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumWidth(400)

        self._workflow = Workflow()
        self._selected_id: str | None = None
        self._edit_enabled = True
        self._cards: dict[str, ActionCard] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        head = QWidget()
        head_layout = QVBoxLayout(head)
        head_layout.setContentsMargins(18, 16, 18, 12)
        head_layout.setSpacing(6)

        top_row = QWidget()
        top_layout = QHBoxLayout(top_row)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(10)
        title_label = QLabel("WORKFLOW")
        title_label.setObjectName("PanelTitle")
        self._count = QLabel("0 Aktionen")
        self._count.setObjectName("PanelMeta")
        top_layout.addWidget(title_label)
        top_layout.addStretch(1)
        top_layout.addWidget(self._count)
        head_layout.addWidget(top_row)

        hint = QLabel("Aktionen werden von oben nach unten ausgeführt.")
        hint.setObjectName("PanelHint")
        head_layout.addWidget(hint)
        layout.addWidget(head)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("CanvasScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self._scroll, 1)

        self._content: QWidget | None = None
        self._rebuild()

    # ------------------------------------------------------------------- model
    def set_workflow(self, workflow: Workflow) -> None:
        self._workflow = workflow
        if self._selected_id is not None and workflow.action_by_id(self._selected_id) is None:
            self._selected_id = None
        self._rebuild()

    def refresh_action(self, action) -> None:
        card = self._cards.get(action.id)
        if card is not None:
            card.update_from(action)

    def set_selected(self, action_id: str | None) -> None:
        self._selected_id = action_id
        for card_id, card in self._cards.items():
            card.set_selected(card_id == action_id)

    def set_edit_enabled(self, enabled: bool) -> None:
        self._edit_enabled = enabled
        for card in self._cards.values():
            card.set_edit_enabled(enabled)

    def scroll_to(self, action_id: str) -> None:
        card = self._cards.get(action_id)
        if card is not None:
            self._scroll.ensureWidgetVisible(card, 0, 24)

    # ------------------------------------------------------------- run markers
    def clear_run_state(self) -> None:
        for card in self._cards.values():
            card.set_state("idle")

    def set_running(self, action_id: str | None) -> None:
        """Mark the active step without clearing finished/failed markers."""
        for card_id, card in self._cards.items():
            if card_id == action_id:
                card.set_state("running")
            elif card.property("state") == "running":
                card.set_state("idle")

    def mark_finished(self, action_id: str) -> None:
        card = self._cards.get(action_id)
        if card is not None:
            card.set_state("done")

    def mark_failed(self, action_id: str) -> None:
        card = self._cards.get(action_id)
        if card is not None:
            card.set_state("failed")

    # --------------------------------------------------------------- internals
    def _rebuild(self) -> None:
        content = QWidget()
        content.setObjectName("CanvasContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 4, 18, 18)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._cards.clear()

        actions = list(self._workflow.actions)
        if not actions:
            layout.addSpacing(36)
            layout.addWidget(EmptyState(), 0, Qt.AlignmentFlag.AlignHCenter)
            layout.addStretch(1)
        else:
            for index, action in enumerate(actions):
                if index:
                    layout.addWidget(Connector())
                card = ActionCard(action, index, len(actions))
                card.set_edit_enabled(self._edit_enabled)
                card.set_selected(action.id == self._selected_id)
                card.clicked.connect(self.action_selected)
                card.move_requested.connect(self.move_requested)
                card.remove_requested.connect(self.remove_requested)
                self._cards[action.id] = card
                layout.addWidget(card)
            layout.addStretch(1)

        # Delete the previous cards lazily: a rebuild can be triggered by a
        # card's own signal, so the sender must not be destroyed mid-emit.
        previous = self._scroll.takeWidget()
        if previous is not None:
            previous.setParent(None)
            previous.deleteLater()
        self._scroll.setWidget(content)
        self._content = content
        count = len(actions)
        self._count.setText("1 Aktion" if count == 1 else f"{count} Aktionen")
