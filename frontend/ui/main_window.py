"""Main window: layout, state machine, persistence and run control."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt, Slot
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from frontend.adapters.protocol import WorkflowFormatError
from frontend.adapters.workflow_adapter import WorkflowAdapter
from frontend.core.execution import EventKind, ExecutionEvent, RunSummary
from frontend.core.models import Action, ActionType, Workflow
from frontend.ui.panels.canvas import WorkflowCanvas
from frontend.ui.panels.library import ActionLibrary
from frontend.ui.panels.properties import PropertiesPanel
from frontend.ui.theme import repolish
from frontend.ui.util import format_duration, safe_filename
from frontend.ui.widgets.common import StatusPill
from frontend.ui.widgets.header import Header
from frontend.ui.widgets.toast import ToastManager
from frontend.ui.worker import WorkflowWorker

__all__ = ["MainWindow"]

WORKFLOW_FILTER = "MACROFLOW Workflow (*.json);;Alle Dateien (*)"
SETTINGS_GEOMETRY = "window/geometry"
SETTINGS_SPLITTER = "window/splitter"
SETTINGS_LAST_DIR = "last_dir"


class MainWindow(QMainWindow):
    def __init__(
        self,
        *,
        adapter: WorkflowAdapter,
        settings: QSettings,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._adapter = adapter
        self._settings = settings

        self._workflow = Workflow()
        self._path: Path | None = None
        self._dirty = False
        self._selected_id: str | None = None

        self._worker: WorkflowWorker | None = None
        self._run_action_count = 0

        self.setWindowTitle("MACROFLOW")
        self.setMinimumSize(1100, 700)
        self.resize(1360, 880)

        self._build_ui()
        self._connect_signals()
        self._install_shortcuts()
        self._restore_state()
        self._update_backend_status()
        self._refresh_all()

    # --------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.header = Header()
        outer.addWidget(self.header)

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(18, 16, 18, 12)
        body_layout.setSpacing(0)

        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setObjectName("BodySplitter")
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setHandleWidth(10)

        self.library = ActionLibrary()
        self.canvas = WorkflowCanvas()
        self.properties = PropertiesPanel()
        self._splitter.addWidget(self.library)
        self._splitter.addWidget(self.canvas)
        self._splitter.addWidget(self.properties)
        self._splitter.setSizes([258, 740, 330])
        self._splitter.setStretchFactor(1, 1)

        body_layout.addWidget(self._splitter)
        outer.addWidget(body, 1)
        outer.addWidget(self._build_footer())

        self._toasts = ToastManager(root)

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("Footer")
        footer.setFixedHeight(42)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(22, 0, 22, 0)
        layout.setSpacing(14)

        self.state_pill = StatusPill("idle", "Bereit")
        self.step_label = QLabel("Bereit für den nächsten Workflow.")
        self.step_label.setObjectName("FooterText")
        self.step_label.setMinimumWidth(0)

        self.duration_label = QLabel("")
        self.duration_label.setObjectName("FooterMeta")
        self.backend_label = QLabel("")
        self.backend_label.setObjectName("FooterMeta")

        layout.addWidget(self.state_pill)
        layout.addWidget(self.step_label, 1)
        layout.addWidget(self.duration_label)
        layout.addWidget(self.backend_label)
        return footer

    def _connect_signals(self) -> None:
        self.header.new_requested.connect(self._on_new)
        self.header.open_requested.connect(self._on_open)
        self.header.save_requested.connect(self._on_save)
        self.header.run_requested.connect(self._on_run)
        self.header.stop_requested.connect(self._on_stop)

        self.library.add_requested.connect(self._on_add_action)
        self.canvas.action_selected.connect(self._select_action)
        self.canvas.move_requested.connect(self._on_move)
        self.canvas.remove_requested.connect(self._on_remove)

        self.properties.parameter_changed.connect(self._on_parameter_changed)
        self.properties.remove_requested.connect(self._on_remove)
        self.properties.workflow_changed.connect(self._on_workflow_changed)

    def _install_shortcuts(self) -> None:
        bindings = (
            ("Ctrl+N", self._on_new),
            ("Ctrl+O", self._on_open),
            ("Ctrl+S", self._on_save),
            ("Ctrl+Shift+S", self._on_save_as),
            ("Ctrl+R", self._on_run),
            ("Ctrl+.", self._on_stop),
        )
        for sequence, handler in bindings:
            action = QAction(self)
            action.setShortcut(QKeySequence(sequence))
            action.triggered.connect(handler)
            self.addAction(action)

    # ------------------------------------------------------------- model state
    def _refresh_all(self) -> None:
        self._refresh_header()
        self._refresh_canvas()
        self._refresh_properties()

    def _refresh_header(self) -> None:
        self.header.set_workflow(self._workflow.name, self._path, self._dirty)
        marker = " •" if self._dirty else ""
        self.setWindowTitle(f"{self._workflow.name}{marker} – MACROFLOW")

    def _refresh_canvas(self) -> None:
        self.canvas.set_workflow(self._workflow)
        self.canvas.set_selected(self._selected_id)

    def _refresh_properties(self) -> None:
        action = self._workflow.action_by_id(self._selected_id)
        if action is not None:
            self.properties.show_action(self._workflow, action)
        else:
            self.properties.show_workflow(self._workflow, self._adapter.backend_info)

    def _mark_dirty(self, dirty: bool = True) -> None:
        if self._dirty != dirty:
            self._dirty = dirty
        self._refresh_header()

    def _set_state(self, state: str, text: str) -> None:
        self.state_pill.set_state(state, text)
        self.header.set_state(state, text)

    def _set_step_text(self, text: str) -> None:
        self.step_label.setText(text)
        self.step_label.setToolTip(text)

    def _update_backend_status(self) -> None:
        info = self._adapter.backend_info
        self.backend_label.setText(f"Backend: {info.name if info.available else 'nicht verbunden'}")
        self.backend_label.setProperty("state", "ok" if info.available else "missing")
        self.backend_label.setToolTip(info.detail)
        repolish(self.backend_label)

    # ------------------------------------------------------------------ actions
    @Slot(object)
    def _on_add_action(self, action_type: ActionType) -> None:
        if self._is_running():
            return
        action = self._workflow.add_action(Action(type=action_type))
        self._selected_id = action.id
        self._mark_dirty()
        self._refresh_canvas()
        self._refresh_properties()
        self.canvas.scroll_to(action.id)
        self._set_step_text(f"„{action.title}“ hinzugefügt – {len(self._workflow.actions)} Aktionen.")

    @Slot(str)
    def _select_action(self, action_id: str) -> None:
        self._selected_id = action_id
        self.canvas.set_selected(action_id)
        self._refresh_properties()

    @Slot(str, int)
    def _on_move(self, action_id: str, offset: int) -> None:
        if self._is_running():
            return
        if self._workflow.move_action(action_id, offset):
            self._mark_dirty()
            self._refresh_canvas()
            self._refresh_properties()

    @Slot(str)
    def _on_remove(self, action_id: str) -> None:
        if self._is_running():
            return
        index = self._workflow.index_of(action_id)
        action = self._workflow.remove_action(action_id)
        if action is None:
            return
        if self._selected_id == action_id:
            remaining = self._workflow.actions
            if remaining:
                neighbour = remaining[min(index, len(remaining) - 1)]
                self._selected_id = neighbour.id
            else:
                self._selected_id = None
        self._mark_dirty()
        self._refresh_canvas()
        self._refresh_properties()
        self._set_step_text(f"„{action.title}“ entfernt.")

    @Slot(str, str, object)
    def _on_parameter_changed(self, action_id: str, key: str, value) -> None:
        action = self._workflow.action_by_id(action_id)
        if action is None:
            return
        action.set(key, value)
        self.canvas.refresh_action(action)
        self._mark_dirty()
        if self._selected_id == action_id:
            self.properties.revalidate()

    @Slot(str, str)
    def _on_workflow_changed(self, field: str, value: str) -> None:
        if field != "name":
            return
        self._workflow.name = value
        self._mark_dirty()

    # ------------------------------------------------------------- persistence
    @Slot()
    def _on_new(self) -> None:
        if self._guard_running("Ein neuer Workflow kann erst nach dem Stoppen erstellt werden."):
            return
        if not self._confirm_discard():
            return
        self._apply_workflow(Workflow(), None)
        self._set_state("idle", "Bereit")
        self._set_step_text("Neuer Workflow erstellt.")
        self._toasts.show("success", "Neuer Workflow", "Der Editor ist leer und bereit.")

    @Slot()
    def _on_open(self) -> None:
        if self._guard_running("Ein Workflow kann erst nach dem Stoppen geladen werden."):
            return
        if not self._confirm_discard():
            return
        directory = str(self._settings.value(SETTINGS_LAST_DIR, str(Path.home())))
        file_name, _ = QFileDialog.getOpenFileName(self, "Workflow laden", directory, WORKFLOW_FILTER)
        if not file_name:
            return
        self._open_path(Path(file_name))

    @Slot()
    def _on_save(self) -> None:
        self._save()

    @Slot()
    def _on_save_as(self) -> None:
        self._save(save_as=True)

    def _save(self, save_as: bool = False) -> bool:
        if self._is_running():
            self._toasts.show(
                "info", "Workflow läuft", "Während einer Ausführung kann nicht gespeichert werden."
            )
            return False

        path = self._path
        if path is None or save_as:
            directory = Path(str(self._settings.value(SETTINGS_LAST_DIR, str(Path.home()))))
            suggestion = directory / f"{safe_filename(self._workflow.name)}.json"
            file_name, _ = QFileDialog.getSaveFileName(
                self, "Workflow speichern", str(suggestion), WORKFLOW_FILTER
            )
            if not file_name:
                return False
            path = Path(file_name)
            if not path.suffix:
                path = path.with_suffix(".json")

        try:
            self._adapter.save_workflow(path, self._workflow)
        except (WorkflowFormatError, OSError) as error:
            self._toasts.show("error", "Speichern fehlgeschlagen", str(error))
            self._set_state("error", "Speichern fehlgeschlagen")
            self._set_step_text(str(error))
            return False

        self._path = path
        self._settings.setValue(SETTINGS_LAST_DIR, str(path.parent))
        self._mark_dirty(False)
        self._toasts.show("success", "Workflow gespeichert", path.name)
        self._set_step_text(f"Gespeichert als {path.name}.")
        return True

    def _open_path(self, path: Path) -> None:
        try:
            workflow = self._adapter.load_workflow(path)
        except (WorkflowFormatError, OSError) as error:
            self._toasts.show("error", "Laden fehlgeschlagen", str(error))
            self._set_state("error", "Laden fehlgeschlagen")
            self._set_step_text(str(error))
            return
        self._apply_workflow(workflow, path)
        self._toasts.show(
            "success", "Workflow geladen", f"{len(workflow.actions)} Aktionen · {path.name}"
        )

    def _apply_workflow(self, workflow: Workflow, path: Path | None) -> None:
        self._workflow = workflow
        self._path = path
        self._dirty = False
        self._selected_id = workflow.actions[0].id if workflow.actions else None
        if path is not None:
            self._settings.setValue(SETTINGS_LAST_DIR, str(path.parent))
        self.duration_label.setText("")
        self._refresh_all()
        self._set_state("idle", "Bereit")
        if path is not None:
            self._set_step_text(f"{len(workflow.actions)} Aktionen aus {path.name} geladen.")

    def _confirm_discard(self) -> bool:
        if not self._dirty:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Ungespeicherte Änderungen")
        box.setText("Der aktuelle Workflow enthält ungespeicherte Änderungen.")
        box.setInformativeText("Möchtest du vor dem Fortfahren speichern?")
        box.setStandardButtons(
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel
        )
        box.setDefaultButton(QMessageBox.StandardButton.Save)
        box.button(QMessageBox.StandardButton.Save).setText("Speichern")
        box.button(QMessageBox.StandardButton.Discard).setText("Verwerfen")
        box.button(QMessageBox.StandardButton.Cancel).setText("Abbrechen")
        result = box.exec()
        if result == QMessageBox.StandardButton.Save:
            return self._save()
        return result == QMessageBox.StandardButton.Discard

    # --------------------------------------------------------------------- run
    def _is_running(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _guard_running(self, message: str) -> bool:
        if self._is_running():
            self._toasts.show("info", "Workflow läuft", message)
            return True
        return False

    @Slot()
    def _on_run(self) -> None:
        if self._worker is not None:
            return

        info = self._adapter.backend_info
        if not self._adapter.is_available:
            self._toasts.show("error", "Backend nicht verfügbar", info.detail)
            self._set_state("error", "Backend fehlt")
            self._set_step_text(info.detail)
            return

        workflow = self._workflow.clone()
        errors = [issue for issue in self._adapter.validate_workflow(workflow) if issue.is_error]
        if errors:
            first = errors[0]
            self._select_error_target(first.action_id)
            self._toasts.show("error", "Workflow unvollständig", first.message)
            self._set_state("error", "Prüfung fehlgeschlagen")
            self._set_step_text(first.message)
            return

        if not workflow.actions:
            self._toasts.show(
                "warning",
                "Kein Schritt vorhanden",
                "Füge mindestens eine Aktion hinzu, bevor du den Workflow startest.",
            )
            return

        self._run_action_count = len(workflow.actions)
        self._worker = WorkflowWorker(self._adapter, workflow, self)
        self._worker.event_received.connect(self._on_run_event)
        self._worker.completed.connect(self._on_run_finished)
        self._worker.finished.connect(self._on_worker_finished)

        self.canvas.clear_run_state()
        self._set_editing_enabled(False)
        self._set_state("running", "Läuft")
        self._set_step_text("Workflow gestartet …")
        self.duration_label.setText("")
        self._worker.start()

    @Slot()
    def _on_stop(self) -> None:
        if not self._is_running():
            return
        self._request_stop()

    def _request_stop(self) -> None:
        self._adapter.stop_workflow()
        self.header.set_stopping()
        self._set_state("running", "Wird gestoppt")
        self._set_step_text("Abbruch angefordert – warte auf die laufende Aktion.")

    @Slot(object)
    def _on_run_event(self, event: ExecutionEvent) -> None:
        if event.kind is EventKind.RUN_STARTED:
            self._set_step_text(event.message)
        elif event.kind is EventKind.ACTION_STARTED:
            self.canvas.set_running(event.action_id)
            position = (event.action_index or 0) + 1
            self._set_step_text(
                f"Schritt {position} von {self._run_action_count}: {event.action_title}"
            )
        elif event.kind is EventKind.ACTION_FINISHED:
            self.canvas.mark_finished(event.action_id or "")
        elif event.kind is EventKind.ACTION_FAILED:
            self.canvas.mark_failed(event.action_id or "")
            self._set_step_text(event.message)
        elif event.kind is EventKind.LOG:
            self._set_step_text(f"{event.action_title}: {event.message}")
        elif event.kind is EventKind.RUN_CANCELLED:
            self._set_step_text(event.message or "Workflow abgebrochen.")

    @Slot(object)
    def _on_run_finished(self, summary: RunSummary) -> None:
        self._set_editing_enabled(True)
        self.duration_label.setText(format_duration(summary.duration))

        if summary.cancelled:
            self._set_state("warning", "Abgebrochen")
            self._toasts.show(
                "warning",
                "Workflow abgebrochen",
                f"{summary.completed} von {summary.total} Aktionen abgeschlossen.",
            )
        elif summary.failed:
            self._set_state("error", "Fehler")
            self._toasts.show(
                "error", "Aktion fehlgeschlagen", summary.error or "Unbekannter Fehler."
            )
        else:
            self._set_state("success", "Abgeschlossen")
            self._toasts.show(
                "success",
                "Workflow abgeschlossen",
                f"{summary.completed} Aktionen in {format_duration(summary.duration)}.",
            )
            self._set_step_text("Alle Aktionen wurden ausgeführt.")

    @Slot()
    def _on_worker_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()

    def _set_editing_enabled(self, enabled: bool) -> None:
        self.library.setEnabled(enabled)
        self.canvas.set_edit_enabled(enabled)
        self.properties.setEnabled(enabled)
        self.header.set_running(not enabled)

    def _select_error_target(self, action_id: str | None) -> None:
        if action_id is None:
            return
        if self._workflow.action_by_id(action_id) is None:
            return
        self._selected_id = action_id
        self.canvas.set_selected(action_id)
        self._refresh_properties()
        self.canvas.scroll_to(action_id)

    # ----------------------------------------------------------------- window
    def _restore_state(self) -> None:
        geometry = self._settings.value(SETTINGS_GEOMETRY)
        if geometry:
            self.restoreGeometry(geometry)
        splitter_state = self._settings.value(SETTINGS_SPLITTER)
        if splitter_state:
            self._splitter.restoreState(splitter_state)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt naming
        if self._is_running():
            answer = QMessageBox.question(
                self,
                "Workflow läuft",
                "Der Workflow läuft noch. Ausführung abbrechen und MACROFLOW beenden?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self._request_stop()
            worker = self._worker
            if worker is not None:
                worker.wait(5000)
        if not self._confirm_discard():
            event.ignore()
            return
        self._settings.setValue(SETTINGS_GEOMETRY, self.saveGeometry())
        self._settings.setValue(SETTINGS_SPLITTER, self._splitter.saveState())
        super().closeEvent(event)
