"""Contract tests for the backend the frontend drives."""

from __future__ import annotations

import threading
import time

import pytest

import frontend.adapters.protocol as protocol
from engine import errors
from engine.api import create_backend
from engine.runner import EngineBackend
from frontend.adapters.protocol import ActionBackend, ActionExecutionError, ExecutionCancelled
from frontend.core.models import Action, ActionType


class StubAction:
    """An action-like object the engine must also cope with."""

    def __init__(self, action_type: object, params: dict[str, object] | None = None) -> None:
        self.type = action_type
        self.params = dict(params or {})

    def get(self, key: str, default: object = None) -> object:
        return self.params.get(key, default)


def wait_action(seconds: float) -> Action:
    return Action(ActionType.WAIT, {"seconds": seconds})


def test_factory_returns_a_protocol_backend() -> None:
    backend = create_backend()

    assert isinstance(backend, ActionBackend)
    assert backend.backend_name.startswith("engine")


def test_engine_raises_the_frontend_error_types() -> None:
    # The runner decides by class, so look-alike exceptions would be reported
    # as unexpected errors instead of readable messages.
    assert errors.ActionExecutionError is protocol.ActionExecutionError
    assert errors.BackendUnavailableError is protocol.BackendUnavailableError
    assert errors.ExecutionCancelled is protocol.ExecutionCancelled


def test_unknown_action_type_is_rejected() -> None:
    with pytest.raises(ActionExecutionError, match="teleport"):
        create_backend().execute(StubAction("teleport"), threading.Event(), lambda _line: None)


def test_missing_action_is_rejected() -> None:
    with pytest.raises(ActionExecutionError):
        create_backend().execute(None, threading.Event(), lambda _line: None)


def test_stop_before_start_raises_cancelled(engine: EngineBackend) -> None:
    cancelled = threading.Event()
    cancelled.set()

    with pytest.raises(ExecutionCancelled):
        engine.execute(wait_action(5.0), cancelled, lambda _line: None)


def test_a_long_wait_returns_when_stopped(engine: EngineBackend) -> None:
    cancelled = threading.Event()
    threading.Timer(0.05, cancelled.set).start()
    started = time.monotonic()

    with pytest.raises(ExecutionCancelled):
        engine.execute(wait_action(30.0), cancelled, lambda _line: None)

    assert time.monotonic() - started < 5.0


def test_wait_reports_its_progress(engine: EngineBackend) -> None:
    lines: list[str] = []

    engine.execute(wait_action(0.01), threading.Event(), lines.append)

    assert any("Warte" in line for line in lines)


def test_a_workflow_action_is_a_read_only_snapshot(engine: EngineBackend) -> None:
    action = Action(ActionType.NOTIFY, {"title": "Titel", "message": "Text"})
    before = dict(action.params)

    engine.execute(action, threading.Event(), lambda _line: None)

    assert action.params == before


def test_backend_without_a_stop_flag_or_logger_still_runs() -> None:
    create_backend().execute(wait_action(0.0))


def test_stop_before_launch_prevents_the_side_effect(engine: EngineBackend, recorder) -> None:
    cancelled = threading.Event()
    cancelled.set()

    with pytest.raises(ExecutionCancelled):
        engine.execute(Action(ActionType.LAUNCH_APP, {"command": "app", "args": ""}), cancelled, lambda _l: None)

    assert recorder.launched == []
