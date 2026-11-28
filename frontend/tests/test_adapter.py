from __future__ import annotations

import threading

import pytest

from frontend.adapters.protocol import (
    BackendInfo,
    BackendUnavailableError,
    FilesystemWorkflowRepository,
)
from frontend.adapters.workflow_adapter import WorkflowAdapter
from frontend.core.models import Action, ActionType, Workflow


class EchoBackend:
    backend_name = "echo"

    def __init__(self) -> None:
        self.calls: list[ActionType] = []

    def execute(self, action, cancel, log) -> None:
        self.calls.append(action.type)
        log("ok")


class BlockingBackend:
    backend_name = "blocking"

    def __init__(self) -> None:
        self.started = threading.Event()

    def execute(self, action, cancel, log) -> None:
        self.started.set()
        cancel.wait(5.0)


def make_adapter(backend, tmp_path) -> WorkflowAdapter:
    available = backend is not None
    return WorkflowAdapter(
        backend=backend,
        backend_info=BackendInfo(available, "echo" if available else "engine", "detail"),
        repository=FilesystemWorkflowRepository(),
    )


def workflow_with(*types: ActionType) -> Workflow:
    workflow = Workflow(name="Adapter")
    for action_type in types:
        workflow.add_action(Action(type=action_type))
    return workflow


def test_availability_reflects_backend() -> None:
    assert make_adapter(None, None).is_available is False
    assert make_adapter(EchoBackend(), None).is_available is True


def test_save_and_load_roundtrip(tmp_path) -> None:
    adapter = make_adapter(EchoBackend(), tmp_path)
    path = tmp_path / "workflow.json"
    workflow = workflow_with(ActionType.WAIT)

    adapter.save_workflow(path, workflow)
    restored = adapter.load_workflow(path)

    assert restored.actions[0].type is ActionType.WAIT


def test_validate_reports_missing_parameters() -> None:
    adapter = make_adapter(EchoBackend(), None)
    issues = adapter.validate_workflow(workflow_with(ActionType.OPEN_URL))

    assert [issue.field for issue in issues] == ["url"]


def test_run_requires_a_backend() -> None:
    adapter = make_adapter(None, None)
    with pytest.raises(BackendUnavailableError):
        adapter.run_workflow(workflow_with(ActionType.WAIT))


def test_run_executes_through_the_adapter() -> None:
    backend = EchoBackend()
    adapter = make_adapter(backend, None)

    summary = adapter.run_workflow(workflow_with(ActionType.WAIT, ActionType.NOTIFY))

    assert backend.calls == [ActionType.WAIT, ActionType.NOTIFY]
    assert summary.ok


def test_stop_workflow_cancels_a_running_run() -> None:
    backend = BlockingBackend()
    adapter = make_adapter(backend, None)
    result: dict[str, object] = {}

    def run() -> None:
        result["summary"] = adapter.run_workflow(workflow_with(ActionType.WAIT, ActionType.NOTIFY))

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    assert backend.started.wait(2.0)

    adapter.stop_workflow()
    thread.join(3.0)

    assert not thread.is_alive()
    summary = result["summary"]
    assert getattr(summary, "cancelled") is True


def test_a_stale_stop_does_not_cancel_the_next_run() -> None:
    adapter = make_adapter(EchoBackend(), None)
    adapter.stop_workflow()

    summary = adapter.run_workflow(workflow_with(ActionType.WAIT))

    assert summary.cancelled is False
    assert summary.completed == 1
