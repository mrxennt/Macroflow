"""Single integration point between the UI and ``engine/`` + ``storage/``.

The operations mirror the contract in ``AGENTS.md``:

    load_workflow / save_workflow / validate_workflow / run_workflow / stop_workflow

``run_workflow`` blocks and must therefore be called on a worker thread; the
UI never touches backend internals directly.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from frontend.adapters.protocol import (
    ActionBackend,
    BackendInfo,
    BackendUnavailableError,
    WorkflowRepository,
)
from frontend.adapters.resolver import resolve_backend
from frontend.core.execution import ExecutionEvent, RunSummary, WorkflowRunner
from frontend.core.models import ValidationIssue, Workflow

__all__ = ["WorkflowAdapter"]


class WorkflowAdapter:
    """Facade the main window talks to."""

    def __init__(
        self,
        backend: ActionBackend | None,
        backend_info: BackendInfo,
        repository: WorkflowRepository,
        *,
        runner_factory: Callable[[ActionBackend], WorkflowRunner] = WorkflowRunner,
    ) -> None:
        self._backend = backend
        self._info = backend_info
        self._repository = repository
        self._runner_factory = runner_factory
        self._cancel = threading.Event()

    # ------------------------------------------------------------------ status
    @property
    def backend_info(self) -> BackendInfo:
        return self._info

    @property
    def is_available(self) -> bool:
        return self._backend is not None

    @classmethod
    def autodetect(cls, repository: WorkflowRepository, module_name: str = "engine.api") -> "WorkflowAdapter":
        """Build an adapter from the optional ``engine.api`` module."""
        backend, info = resolve_backend(module_name)
        return cls(backend=backend, backend_info=info, repository=repository)

    # ------------------------------------------------------------- persistence
    def load_workflow(self, path: str | Path) -> Workflow:
        """Read a workflow document (raises :class:`WorkflowFormatError`)."""
        return self._repository.load(path)

    def save_workflow(self, path: str | Path, workflow: Workflow) -> None:
        """Write a workflow document (raises :class:`WorkflowFormatError`)."""
        self._repository.save(path, workflow)

    # -------------------------------------------------------------- validation
    def validate_workflow(self, workflow: Workflow) -> list[ValidationIssue]:
        """Validate a workflow before it is handed to the backend.

        The check is local on purpose: it must work while no backend is
        connected, so the editor can report problems immediately.
        """
        return workflow.validate()

    # --------------------------------------------------------------- execution
    def run_workflow(
        self,
        workflow: Workflow,
        on_event: Callable[[ExecutionEvent], None] | None = None,
    ) -> RunSummary:
        """Run ``workflow`` synchronously; call from a worker thread only."""
        if self._backend is None:
            raise BackendUnavailableError(self._info.detail)
        self._cancel.clear()
        runner = self._runner_factory(self._backend)
        return runner.run(workflow, on_event, self._cancel)

    def stop_workflow(self) -> None:
        """Ask the running workflow to stop; safe from the GUI thread."""
        self._cancel.set()
