from __future__ import annotations

import threading

from frontend.adapters.protocol import ActionExecutionError, ExecutionCancelled
from frontend.core.execution import EventKind, WorkflowRunner
from frontend.core.models import Action, ActionType, Workflow


class RecordingBackend:
    backend_name = "recording"

    def __init__(self, *, fail_on: ActionType | None = None, cancel_on: ActionType | None = None) -> None:
        self.calls: list[ActionType] = []
        self.logs: list[str] = []
        self._fail_on = fail_on
        self._cancel_on = cancel_on

    def execute(self, action, cancel, log) -> None:
        self.calls.append(action.type)
        log(f"{action.type.value} läuft")
        if self._cancel_on is action.type:
            cancel.set()
        if self._fail_on is action.type:
            raise ActionExecutionError("kaputt")


class CancellingBackend:
    backend_name = "cancelling"

    def execute(self, action, cancel, log) -> None:
        raise ExecutionCancelled()


class BoomBackend:
    backend_name = "boom"

    def execute(self, action, cancel, log) -> None:
        raise ValueError("unerwartet")


def workflow_with(*types: ActionType) -> Workflow:
    workflow = Workflow(name="Test")
    for action_type in types:
        workflow.add_action(Action(type=action_type))
    return workflow


def test_runs_actions_in_order() -> None:
    backend = RecordingBackend()
    workflow = workflow_with(ActionType.WAIT, ActionType.NOTIFY, ActionType.OPEN_URL)
    events = []

    summary = WorkflowRunner(backend).run(workflow, events.append)

    assert backend.calls == [ActionType.WAIT, ActionType.NOTIFY, ActionType.OPEN_URL]
    assert summary.completed == 3
    assert summary.total == 3
    assert summary.ok
    assert not summary.cancelled and not summary.failed
    kinds = [event.kind for event in events]
    assert kinds[0] is EventKind.RUN_STARTED
    assert kinds[-1] is EventKind.RUN_FINISHED
    assert kinds.count(EventKind.ACTION_FINISHED) == 3
    assert EventKind.LOG in kinds

    started = [event for event in events if event.kind is EventKind.ACTION_STARTED]
    assert [event.action_index for event in started] == [0, 1, 2]


def test_failure_stops_the_run_and_reports_the_reason() -> None:
    backend = RecordingBackend(fail_on=ActionType.NOTIFY)
    workflow = workflow_with(ActionType.WAIT, ActionType.NOTIFY, ActionType.OPEN_URL)
    events = []

    summary = WorkflowRunner(backend).run(workflow, events.append)

    assert backend.calls == [ActionType.WAIT, ActionType.NOTIFY]
    assert summary.failed is True
    assert summary.completed == 1
    assert summary.error == "kaputt"

    failed = [event for event in events if event.kind is EventKind.ACTION_FAILED]
    assert len(failed) == 1
    assert failed[0].action_index == 1
    assert failed[0].message == "kaputt"


def test_unexpected_backend_error_is_reported() -> None:
    workflow = workflow_with(ActionType.WAIT)
    summary = WorkflowRunner(BoomBackend()).run(workflow)

    assert summary.failed is True
    assert summary.error is not None
    assert "Unerwarteter Fehler" in summary.error
    assert "ValueError" in summary.error


def test_cancel_before_start_executes_nothing() -> None:
    backend = RecordingBackend()
    cancel = threading.Event()
    cancel.set()
    events = []

    summary = WorkflowRunner(backend).run(workflow_with(ActionType.WAIT), events.append, cancel)

    assert backend.calls == []
    assert summary.cancelled is True
    assert any(event.kind is EventKind.RUN_CANCELLED for event in events)


def test_backend_can_abort_mid_action() -> None:
    workflow = workflow_with(ActionType.WAIT, ActionType.NOTIFY)
    summary = WorkflowRunner(CancellingBackend()).run(workflow)

    assert summary.cancelled is True
    assert summary.completed == 0


def test_cancel_flag_stops_between_actions() -> None:
    backend = RecordingBackend(cancel_on=ActionType.WAIT)
    workflow = workflow_with(ActionType.WAIT, ActionType.NOTIFY)

    summary = WorkflowRunner(backend).run(workflow)

    assert backend.calls == [ActionType.WAIT]
    assert summary.cancelled is True
    assert summary.completed == 1
