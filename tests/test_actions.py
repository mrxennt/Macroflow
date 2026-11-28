"""Per action tests: parameters are validated before anything happens."""

from __future__ import annotations

import threading

import pytest

from engine.actions import wait as wait_action
from engine.errors import ActionExecutionError
from engine.runner import EngineBackend
from frontend.core.models import Action, ActionType

STOP = threading.Event()


def run(engine: EngineBackend, action: Action | object, lines: list[str] | None = None) -> None:
    engine.execute(action, STOP, (lines if lines is not None else []).append)


def test_launch_app_starts_the_configured_program(engine: EngineBackend, recorder) -> None:
    lines: list[str] = []

    run(engine, Action(ActionType.LAUNCH_APP, {"command": "C:\\Apps\\Tool.exe", "args": '--flag "zwei worte"'}), lines)

    assert recorder.launched == [("C:\\Apps\\Tool.exe", '--flag "zwei worte"')]
    assert any("Gestartet: Tool.exe (PID 4242)" in line for line in lines)


def test_launch_app_requires_a_program(engine: EngineBackend, recorder) -> None:
    with pytest.raises(ActionExecutionError):
        run(engine, Action(ActionType.LAUNCH_APP, {"command": "  ", "args": ""}))

    assert recorder.launched == []


def test_notify_uses_the_default_title(engine: EngineBackend, recorder) -> None:
    run(engine, Action(ActionType.NOTIFY, {"message": "Fertig"}))

    assert recorder.notified == [("MACROFLOW", "Fertig")]


def test_notify_requires_a_message(engine: EngineBackend, recorder) -> None:
    with pytest.raises(ActionExecutionError):
        run(engine, Action(ActionType.NOTIFY, {"title": "Titel", "message": "   "}))

    assert recorder.notified == []


def test_open_url_opens_the_address(engine: EngineBackend, recorder) -> None:
    run(engine, Action(ActionType.OPEN_URL, {"url": "https://example.com/docs"}))

    assert recorder.opened == ["https://example.com/docs"]


@pytest.mark.parametrize("url", ["ftp://example.com", "file:///etc/passwd", "javascript:alert(1)", "example.com"])
def test_open_url_rejects_anything_but_web_addresses(engine: EngineBackend, recorder, url: str) -> None:
    with pytest.raises(ActionExecutionError):
        run(engine, Action(ActionType.OPEN_URL, {"url": url}))

    assert recorder.opened == []


def test_wait_rejects_negative_values() -> None:
    class NegativeWait:
        type = ActionType.WAIT
        params = {"seconds": -1.0}

        def get(self, key: str, default: object = None) -> object:
            return self.params.get(key, default)

    with pytest.raises(ActionExecutionError, match="negativ"):
        wait_action._seconds(NegativeWait())


def test_wait_rejects_non_numbers() -> None:
    class TextWait:
        type = ActionType.WAIT
        params = {"seconds": "bald"}

        def get(self, key: str, default: object = None) -> object:
            return self.params.get(key, default)

    with pytest.raises(ActionExecutionError, match="keine Zahl"):
        wait_action._seconds(TextWait())


def test_wait_rejects_endless_values() -> None:
    class EndlessWait:
        type = ActionType.WAIT
        params = {"seconds": float("inf")}

        def get(self, key: str, default: object = None) -> object:
            return self.params.get(key, default)

    with pytest.raises(ActionExecutionError):
        wait_action._seconds(EndlessWait())


def test_wait_accepts_the_documented_maximum() -> None:
    action = Action(ActionType.WAIT, {"seconds": wait_action.MAX_SECONDS})

    assert wait_action._seconds(action) == wait_action.MAX_SECONDS
