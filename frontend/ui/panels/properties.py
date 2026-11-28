"""Right sidebar: parameters of the selected action or workflow metadata."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from frontend.adapters.protocol import BackendInfo
from frontend.core.models import Action, ParameterSpec, Workflow
from frontend.ui.theme import repolish
from frontend.ui.util import format_seconds
from frontend.ui.widgets.common import make_button

__all__ = ["PropertiesPanel"]

_FILE_FILTER = (
    "Programme (*.exe *.bat *.cmd *.ps1 *.sh *.py *.app);;Alle Dateien (*)"
    if sys.platform.startswith("win")
    else "Programme (*);;Alle Dateien (*)"
)


class PropertiesPanel(QFrame):
    """Reads and edits the parameters of one action."""

    parameter_changed = Signal(str, str, object)
    remove_requested = Signal(str)
    workflow_changed = Signal(str, str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setMinimumWidth(304)

        self._workflow: Workflow | None = None
        self._action: Action | None = None
        self._field_hints: dict[str, QLabel] = {}
        self._field_specs: dict[str, ParameterSpec] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        head = QWidget()
        head_layout = QVBoxLayout(head)
        head_layout.setContentsMargins(18, 16, 18, 12)
        head_layout.setSpacing(5)
        title = QLabel("EIGENSCHAFTEN")
        title.setObjectName("PanelTitle")
        self._heading = QLabel("Workflow")
        self._heading.setObjectName("PropertyHeading")
        self._sub = QLabel("Allgemein")
        self._sub.setObjectName("PropertySub")
        head_layout.addWidget(title)
        head_layout.addWidget(self._heading)
        head_layout.addWidget(self._sub)
        layout.addWidget(head)

        self._scroll = QScrollArea()
        self._scroll.setObjectName("PanelScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self._scroll, 1)

        self._content: QWidget | None = None
        self.show_workflow(Workflow(), BackendInfo(False, "engine", ""))

    # ------------------------------------------------------------------ public
    def show_action(self, workflow: Workflow, action: Action) -> None:
        self._workflow = workflow
        self._action = action
        self._field_hints.clear()
        self._field_specs.clear()

        position = workflow.index_of(action.id) + 1
        self._heading.setText(action.spec.title)
        self._sub.setText(f"Schritt {position} von {len(workflow.actions)}")

        content, layout = self._new_content()

        type_label = QLabel(f"Typ: {action.type.value} · ID: {action.id}")
        type_label.setObjectName("PanelHint")
        type_label.setToolTip(action.id)
        layout.addWidget(type_label)

        layout.addWidget(self._section_label("Parameter"))

        for parameter in action.spec.parameters:
            block = QWidget()
            block_layout = QVBoxLayout(block)
            block_layout.setContentsMargins(0, 0, 0, 0)
            block_layout.setSpacing(4)

            label = QLabel(f"{parameter.label} *" if parameter.required else parameter.label)
            label.setObjectName("FieldLabel")
            block_layout.addWidget(label)

            block_layout.addWidget(self._create_editor(parameter, action.get(parameter.key)))

            hint = QLabel(parameter.help)
            hint.setObjectName("FieldHint")
            hint.setWordWrap(True)
            block_layout.addWidget(hint)
            self._field_hints[parameter.key] = hint
            self._field_specs[parameter.key] = parameter
            layout.addWidget(block)

        layout.addStretch(1)

        remove_button = make_button("Aktion entfernen", role="danger")
        remove_button.clicked.connect(lambda: self.remove_requested.emit(action.id))
        layout.addWidget(remove_button)

        self._revalidate()

    def show_workflow(self, workflow: Workflow, backend_info: BackendInfo) -> None:
        self._workflow = workflow
        self._action = None
        self._field_hints.clear()
        self._field_specs.clear()
        self._heading.setText("Workflow")
        self._sub.setText("Allgemein")

        content, layout = self._new_content()

        name_edit = QLineEdit(workflow.name)
        name_edit.setPlaceholderText("Neuer Workflow")
        name_edit.setMaxLength(80)
        name_edit.textChanged.connect(lambda text: self.workflow_changed.emit("name", text))
        layout.addWidget(
            self._field_block("Name", name_edit, "Erscheint in der Kopfzeile und im Dateinamen.")
        )

        layout.addWidget(self._section_label("Übersicht"))
        layout.addWidget(self._build_stats(workflow, backend_info))

        hint = QLabel("Wähle im Editor eine Aktion aus, um ihre Parameter zu bearbeiten.")
        hint.setObjectName("PanelHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)

    def revalidate(self) -> None:
        self._revalidate()

    # --------------------------------------------------------------- internals
    def _new_content(self) -> tuple[QWidget, QVBoxLayout]:
        content = QWidget()
        content.setObjectName("PanelContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 4, 18, 18)
        layout.setSpacing(12)
        # Lazy deletion: the panel can be rebuilt from a widget's own signal.
        previous = self._scroll.takeWidget()
        if previous is not None:
            previous.setParent(None)
            previous.deleteLater()
        self._scroll.setWidget(content)
        self._content = content
        return content, layout

    def _section_label(self, text: str) -> QLabel:
        label = QLabel(text.upper())
        label.setObjectName("SectionLabel")
        return label

    def _field_block(self, title: str, editor: QWidget, hint_text: str) -> QWidget:
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        label = QLabel(title)
        label.setObjectName("FieldLabel")
        layout.addWidget(label)
        layout.addWidget(editor)
        hint = QLabel(hint_text)
        hint.setObjectName("FieldHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return block

    def _create_editor(self, parameter: ParameterSpec, value) -> QWidget:
        action_id = self._action.id if self._action is not None else ""

        if parameter.kind == "float":
            spin = QDoubleSpinBox()
            spin.setDecimals(max(0, parameter.decimals))
            spin.setRange(
                float(parameter.minimum if parameter.minimum is not None else 0.0),
                float(parameter.maximum if parameter.maximum is not None else 1_000_000.0),
            )
            spin.setSingleStep(parameter.step)
            spin.setSuffix(parameter.suffix)
            spin.setValue(float(value))
            spin.valueChanged.connect(
                lambda number: self.parameter_changed.emit(action_id, parameter.key, float(number))
            )
            return spin

        if parameter.kind == "int":
            spin_int = QSpinBox()
            spin_int.setRange(
                int(parameter.minimum if parameter.minimum is not None else 0),
                int(parameter.maximum if parameter.maximum is not None else 2_147_483_647),
            )
            spin_int.setSingleStep(max(1, int(parameter.step)))
            spin_int.setSuffix(parameter.suffix)
            spin_int.setValue(int(value))
            spin_int.valueChanged.connect(
                lambda number: self.parameter_changed.emit(action_id, parameter.key, int(number))
            )
            return spin_int

        if parameter.kind == "choice":
            combo = QComboBox()
            for choice_value, choice_label in parameter.choices:
                combo.addItem(choice_label, choice_value)
            index = combo.findData(value)
            if index >= 0:
                combo.setCurrentIndex(index)
            combo.currentIndexChanged.connect(
                lambda _index: self.parameter_changed.emit(action_id, parameter.key, combo.currentData())
            )
            return combo

        if parameter.kind == "path":
            container = QWidget()
            row = QHBoxLayout(container)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            edit = QLineEdit(str(value))
            edit.setPlaceholderText(parameter.placeholder)
            edit.textChanged.connect(
                lambda text: self.parameter_changed.emit(action_id, parameter.key, text)
            )
            browse = make_button("…", role="ghost", tooltip="Datei auswählen")
            browse.setFixedWidth(34)
            browse.clicked.connect(lambda: self._browse(edit))
            row.addWidget(edit, 1)
            row.addWidget(browse)
            return container

        edit = QLineEdit(str(value))
        edit.setPlaceholderText(parameter.placeholder)
        edit.textChanged.connect(
            lambda text: self.parameter_changed.emit(action_id, parameter.key, text)
        )
        return edit

    def _browse(self, edit: QLineEdit) -> None:
        start = edit.text().strip() or str(Path.home())
        file_name, _ = QFileDialog.getOpenFileName(self, "Programm auswählen", start, _FILE_FILTER)
        if file_name:
            edit.setText(file_name)

    def _build_stats(self, workflow: Workflow, backend_info: BackendInfo) -> QFrame:
        card = QFrame()
        card.setObjectName("StatCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        rows = [
            ("Aktionen", f"{len(workflow.actions)}"),
            ("Wartezeit", format_seconds(workflow.total_wait_seconds())),
            ("Workflow-ID", workflow.id),
            ("Backend", backend_info.name if backend_info.available else "nicht verbunden"),
        ]
        for key, value in rows:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            key_label = QLabel(key)
            key_label.setObjectName("MetaKey")
            value_label = QLabel(value)
            value_label.setObjectName("MetaValue")
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            tooltip = ""
            if key == "Backend":
                tooltip = backend_info.detail
            elif key == "Workflow-ID":
                tooltip = workflow.id
            value_label.setToolTip(tooltip)
            row.addWidget(key_label)
            row.addStretch(1)
            row.addWidget(value_label)
            layout.addLayout(row)
        return card

    def _revalidate(self) -> None:
        if self._action is None or not self._field_hints:
            return
        messages = {
            issue.field: issue.message
            for issue in self._action.validate()
            if issue.field is not None
        }
        for key, hint in self._field_hints.items():
            message = messages.get(key)
            spec = self._field_specs.get(key)
            if message:
                hint.setText(message)
                hint.setToolTip(message)
                hint.setProperty("invalid", "true")
            else:
                hint.setText(spec.help if spec is not None else "")
                hint.setToolTip("")
                hint.setProperty("invalid", "false")
            repolish(hint)
