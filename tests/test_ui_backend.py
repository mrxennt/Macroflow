"""Headless UI integration: the real engine driving the real window.

The frontend's own smoke test uses a stub backend, the backend tests use a fake
frontend. This module joins both halves: ``MainWindow`` + ``WorkflowAdapter`` on
top of ``EngineBackend`` and the JSON repository, with the system side effects
replaced. Skipped when PySide6 is not installed.
"""

from __future__ import annotations

import os
import time

import pytest

pytest.importorskip("PySide6")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from engine.runner import EngineBackend  # noqa: E402
from engine.services import Services  # noqa: E402
from frontend.adapters.protocol import BackendInfo  # noqa: E402
from frontend.adapters.workflow_adapter import WorkflowAdapter  # noqa: E402
from frontend.core.models import ActionType  # noqa: E402
from frontend.ui.main_window import MainWindow  # noqa: E402
from storage.repository import JsonWorkflowRepository  # noqa: E402


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


def wait_until(app, predicate, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_the_window_runs_a_workflow_through_the_engine(app, tmp_path) -> None:
    calls: list[str] = []

    def launch(command: str, arguments: str) -> int:
        calls.append(f"launch:{command}")
        return 4242

    def notify(title: str, message: str) -> str:
        calls.append(f"notify:{message}")
        return "test"

    def open_url(url: str) -> str:
        calls.append(f"open:{url}")
        return "test"

    backend = EngineBackend(
        Services(launch_program=launch, send_notification=notify, open_in_browser=open_url)
    )
    adapter = WorkflowAdapter(
        backend=backend,
        backend_info=BackendInfo(True, backend.backend_name, "verbunden"),
        repository=JsonWorkflowRepository(),
    )
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(adapter=adapter, settings=settings)
    window._dirty = False

    window.library.add_requested.emit(ActionType.WAIT)
    window.library.add_requested.emit(ActionType.NOTIFY)
    window._workflow.actions[0].set("seconds", 0.1)
    window._workflow.actions[1].set("message", "Fertig")

    window.header.run_requested.emit()
    assert wait_until(app, lambda: window._worker is None)

    assert calls == ["notify:Fertig"]
    assert window.state_pill.property("state") == "success"

    window._dirty = False
    window.close()
