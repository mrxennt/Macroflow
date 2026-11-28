"""The real wiring: frontend resolver, adapter and runner with the engine."""

from __future__ import annotations

import threading

from engine.api import create_backend
from engine.services import Services
from frontend.adapters.protocol import BackendInfo
from frontend.adapters.resolver import resolve_backend
from frontend.adapters.workflow_adapter import WorkflowAdapter
from frontend.core.execution import EventKind
from frontend.core.models import Action, ActionType, Workflow
from storage.repository import JsonWorkflowRepository


def fake_services() -> tuple[Services, list[str]]:
    calls: list[str] = []

    def launch(command: str, arguments: str) -> int:
        calls.append(f"launch:{command} {arguments}".strip())
        return 4242

    def notify(title: str, message: str) -> str:
        calls.append(f"notify:{title}:{message}")
        return "test"

    def open_url(url: str) -> str:
        calls.append(f"open:{url}")
        return "test"

    return (
        Services(launch_program=launch, send_notification=notify, open_in_browser=open_url),
        calls,
    )


def adapter(backend) -> WorkflowAdapter:
    return WorkflowAdapter(
        backend=backend,
        backend_info=BackendInfo(True, "engine", "verbunden"),
        repository=JsonWorkflowRepository(),
    )


def test_the_frontend_finds_the_engine_backend() -> None:
    backend, info = resolve_backend("engine.api")

    assert info.available is True
    assert backend is not None
    assert info.name.startswith("engine")


def test_the_adapter_runs_a_full_workflow() -> None:
    services, calls = fake_services()
    workflow = Workflow(
        name="Deploy",
        actions=[
            Action(ActionType.WAIT, {"seconds": 0.01}),
            Action(ActionType.LAUNCH_APP, {"command": "C:\\Apps\\Tool.exe", "args": "--fast"}),
            Action(ActionType.NOTIFY, {"title": "Fertig", "message": "Deploy abgeschlossen"}),
            Action(ActionType.OPEN_URL, {"url": "https://example.com"}),
        ],
    )
    events = []

    summary = adapter(create_backend_with(services)).run_workflow(workflow, events.append)

    assert summary.ok
    assert summary.completed == 4
    assert calls == [
        "launch:C:\\Apps\\Tool.exe --fast",
        "notify:Fertig:Deploy abgeschlossen",
        "open:https://example.com",
    ]
    finished = [event for event in events if event.kind is EventKind.ACTION_FINISHED]
    assert len(finished) == 4
    assert events[-1].kind is EventKind.RUN_FINISHED


def test_the_adapter_stops_the_engine_mid_wait() -> None:
    services, calls = fake_services()
    running = adapter(create_backend_with(services))
    workflow = Workflow(name="Lang", actions=[Action(ActionType.WAIT, {"seconds": 30})])
    result: dict[str, object] = {}

    thread = threading.Thread(
        target=lambda: result.update(summary=running.run_workflow(workflow)),
        daemon=True,
    )
    thread.start()
    threading.Event().wait(0.1)
    running.stop_workflow()
    thread.join(5.0)

    assert not thread.is_alive()
    summary = result["summary"]
    assert getattr(summary, "cancelled") is True
    assert calls == []


def test_a_failing_action_stops_the_run_with_the_german_message() -> None:
    services, calls = fake_services()
    workflow = Workflow(
        name="Kaputt",
        actions=[
            Action(ActionType.NOTIFY, {"title": "Titel", "message": "   "}),
            Action(ActionType.OPEN_URL, {"url": "https://example.com"}),
        ],
    )

    summary = adapter(create_backend_with(services)).run_workflow(workflow)

    assert summary.failed is True
    assert summary.error is not None and "keinen Text" in summary.error
    assert calls == []


def create_backend_with(services: Services):
    from engine.runner import EngineBackend

    return EngineBackend(services)
