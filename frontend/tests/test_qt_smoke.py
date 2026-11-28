"""Headless Qt smoke tests for window wiring (skipped without PySide6)."""

from __future__ import annotations

import time

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QSettings  # noqa: E402

from frontend.adapters.protocol import BackendInfo, FilesystemWorkflowRepository  # noqa: E402
from frontend.adapters.workflow_adapter import WorkflowAdapter  # noqa: E402
from frontend.core.models import ActionType  # noqa: E402
from frontend.ui.main_window import MainWindow  # noqa: E402


class StubBackend:
    backend_name = "stub"

    def __init__(self) -> None:
        self.calls = []

    def execute(self, action, cancel, log) -> None:
        self.calls.append(action.type)


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication

    application = QApplication.instance() or QApplication([])
    yield application


def build_window(tmp_path, backend=None) -> MainWindow:
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    info = (
        BackendInfo(True, "stub", "verbunden")
        if backend is not None
        else BackendInfo(False, "engine", "nicht vorhanden")
    )
    adapter = WorkflowAdapter(
        backend=backend,
        backend_info=info,
        repository=FilesystemWorkflowRepository(),
    )
    window = MainWindow(adapter=adapter, settings=settings)
    window._dirty = False  # closing must never open a modal dialog in tests
    return window


def close_window(window: MainWindow) -> None:
    """Close without hitting the modal "unsaved changes" dialog."""
    window._dirty = False
    window.close()


def wait_until(app, predicate, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_window_builds_with_all_panels(app, tmp_path) -> None:
    window = build_window(tmp_path)
    assert window.canvas is not None
    assert window.library is not None
    assert window.properties is not None
    assert window._workflow.actions == []
    assert window.state_pill.property("state") == "idle"
    close_window(window)


def test_library_adds_and_removes_actions(app, tmp_path) -> None:
    window = build_window(tmp_path)

    window.library.add_requested.emit(ActionType.WAIT)
    app.processEvents()

    assert len(window._workflow.actions) == 1
    assert window._workflow.actions[0].type is ActionType.WAIT
    assert window._dirty is True
    assert window.properties._heading.text() == "Wait"
    assert window.canvas._count.text() == "1 Aktion"

    action_id = window._workflow.actions[0].id
    window.canvas.remove_requested.emit(action_id)
    app.processEvents()

    assert window._workflow.actions == []
    assert window.properties._heading.text() == "Workflow"
    close_window(window)


def test_running_without_backend_reports_error(app, tmp_path) -> None:
    window = build_window(tmp_path, backend=None)
    window.library.add_requested.emit(ActionType.OPEN_URL)
    window._workflow.actions[0].set("url", "https://example.com")
    window.header.run_requested.emit()
    app.processEvents()

    assert window._worker is None
    assert window.state_pill.property("state") == "error"
    close_window(window)


def test_invalid_workflow_is_not_started(app, tmp_path) -> None:
    window = build_window(tmp_path, backend=StubBackend())
    window.library.add_requested.emit(ActionType.OPEN_URL)
    window.header.run_requested.emit()
    app.processEvents()

    assert window._worker is None
    assert window.state_pill.property("state") == "error"
    assert window._selected_id == window._workflow.actions[0].id
    close_window(window)


def test_run_executes_the_workflow_off_the_gui_thread(app, tmp_path) -> None:
    backend = StubBackend()
    window = build_window(tmp_path, backend=backend)
    window.library.add_requested.emit(ActionType.WAIT)
    window.library.add_requested.emit(ActionType.OPEN_URL)
    window._workflow.actions[1].set("url", "https://example.com")

    window.header.run_requested.emit()
    assert wait_until(app, lambda: window._worker is None)

    assert [call.value for call in backend.calls] == ["wait", "open_url"]
    assert window.state_pill.property("state") == "success"
    close_window(window)
