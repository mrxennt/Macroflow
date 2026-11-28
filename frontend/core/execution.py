"""Workflow orchestration.

Runs on a worker thread (see ``frontend/ui/worker.py``) and emits immutable
events; it never touches Qt or widgets, which keeps it testable headless.

The runner only sequences actions and handles cancellation – performing an
action is always the job of the injected backend (`engine/`).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable

from frontend.adapters.protocol import (
    ActionBackend,
    ActionExecutionError,
    BackendUnavailableError,
    ExecutionCancelled,
)
from frontend.core.models import Workflow

__all__ = [
    "EventKind",
    "ExecutionEvent",
    "RunSummary",
    "WorkflowRunner",
]


class EventKind(str, Enum):
    RUN_STARTED = "run_started"
    ACTION_STARTED = "action_started"
    ACTION_FINISHED = "action_finished"
    ACTION_FAILED = "action_failed"
    RUN_FINISHED = "run_finished"
    RUN_CANCELLED = "run_cancelled"
    LOG = "log"


@dataclass(frozen=True)
class ExecutionEvent:
    """One progress notification from the runner."""

    kind: EventKind
    action_index: int | None = None
    action_id: str | None = None
    action_title: str = ""
    message: str = ""
    elapsed: float = 0.0


@dataclass(frozen=True)
class RunSummary:
    """Final state of a run."""

    total: int
    completed: int = 0
    cancelled: bool = False
    failed: bool = False
    error: str | None = None
    duration: float = 0.0

    @property
    def ok(self) -> bool:
        return not self.cancelled and not self.failed


class WorkflowRunner:
    """Executes the actions of a workflow in order."""

    def __init__(
        self,
        backend: ActionBackend,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._backend = backend
        self._clock = clock

    def run(
        self,
        workflow: Workflow,
        on_event: Callable[[ExecutionEvent], None] | None = None,
        cancel: threading.Event | None = None,
    ) -> RunSummary:
        emit = on_event or (lambda _event: None)
        stop = cancel or threading.Event()
        actions = list(workflow.actions)
        total = len(actions)
        started_at = self._clock()
        completed = 0

        emit(ExecutionEvent(EventKind.RUN_STARTED, message=f"{total} Aktionen"))

        if stop.is_set():
            return self._cancel_summary(total, completed, started_at, emit)

        for index, action in enumerate(actions):
            if stop.is_set():
                return self._cancel_summary(total, completed, started_at, emit)

            emit(
                ExecutionEvent(
                    EventKind.ACTION_STARTED,
                    action_index=index,
                    action_id=action.id,
                    action_title=action.title,
                )
            )
            step_started = self._clock()

            def log(message: str, _action=action, _index=index) -> None:
                emit(
                    ExecutionEvent(
                        EventKind.LOG,
                        action_index=_index,
                        action_id=_action.id,
                        action_title=_action.title,
                        message=message,
                    )
                )

            try:
                self._backend.execute(action, stop, log)
            except ExecutionCancelled:
                return self._cancel_summary(
                    total,
                    completed,
                    started_at,
                    emit,
                    message=f"Abgebrochen bei „{action.title}“.",
                )
            except (ActionExecutionError, BackendUnavailableError) as error:
                return self._fail_summary(total, completed, started_at, emit, action, index, str(error), step_started)
            except Exception as error:  # unexpected backend bug
                message = f"Unerwarteter Fehler in „{action.title}“: {type(error).__name__}: {error}"
                return self._fail_summary(total, completed, started_at, emit, action, index, message, step_started)

            completed += 1
            emit(
                ExecutionEvent(
                    EventKind.ACTION_FINISHED,
                    action_index=index,
                    action_id=action.id,
                    action_title=action.title,
                    elapsed=self._clock() - step_started,
                )
            )

            if stop.is_set():
                return self._cancel_summary(total, completed, started_at, emit)

        duration = self._clock() - started_at
        emit(
            ExecutionEvent(
                EventKind.RUN_FINISHED,
                message=f"{completed} Aktionen ausgeführt",
                elapsed=duration,
            )
        )
        return RunSummary(total=total, completed=completed, duration=duration)

    # ------------------------------------------------------------------ helpers
    def _cancel_summary(
        self,
        total: int,
        completed: int,
        started_at: float,
        emit: Callable[[ExecutionEvent], None],
        *,
        message: str = "Workflow abgebrochen.",
    ) -> RunSummary:
        duration = self._clock() - started_at
        emit(ExecutionEvent(EventKind.RUN_CANCELLED, message=message, elapsed=duration))
        return RunSummary(total=total, completed=completed, cancelled=True, duration=duration)

    def _fail_summary(
        self,
        total: int,
        completed: int,
        started_at: float,
        emit: Callable[[ExecutionEvent], None],
        action,
        index: int,
        message: str,
        step_started: float,
    ) -> RunSummary:
        emit(
            ExecutionEvent(
                EventKind.ACTION_FAILED,
                action_index=index,
                action_id=action.id,
                action_title=action.title,
                message=message,
                elapsed=self._clock() - step_started,
            )
        )
        return RunSummary(
            total=total,
            completed=completed,
            failed=True,
            error=message,
            duration=self._clock() - started_at,
        )
