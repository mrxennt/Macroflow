"""Adapter contracts between the frontend and the backend.

``engine/`` and ``storage/`` are owned by other agents. This module defines the
only interfaces the frontend relies on, so a backend can be plugged in without
touching UI code. See ``frontend/docs/BACKEND_INTERFACE.md``.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol, runtime_checkable

from frontend.core.models import Action, Workflow
from frontend.core.serialization import WorkflowFormatError, load_workflow, save_workflow

__all__ = [
    "ActionBackend",
    "ActionExecutionError",
    "BackendInfo",
    "BackendUnavailableError",
    "ExecutionCancelled",
    "FilesystemWorkflowRepository",
    "WorkflowFormatError",
    "WorkflowRepository",
]


@dataclass(frozen=True)
class BackendInfo:
    """Availability of the execution backend, shown in the status footer."""

    available: bool
    name: str
    detail: str


class ActionExecutionError(RuntimeError):
    """An action failed while running. The message is shown to the user."""


class BackendUnavailableError(RuntimeError):
    """No execution backend is connected; the run cannot start."""


class ExecutionCancelled(RuntimeError):
    """Raised by a backend that noticed the cancellation flag."""


@runtime_checkable
class ActionBackend(Protocol):
    """Executes one action at a time on behalf of the frontend.

    The frontend owns sequencing, progress reporting and cancellation polling
    between steps; the backend only performs the side effect of a single
    action::

        backend.execute(action, cancel, log)

    Contract:
      * ``action`` is a snapshot – the backend must not mutate it.
      * ``cancel`` is shared with the UI thread. Long running work (waiting,
        launching, polling) has to observe it and return promptly, raising
        :class:`ExecutionCancelled` or returning normally.
      * ``log`` forwards a short progress line to the UI thread.
      * Raise :class:`ActionExecutionError` (or :class:`BackendUnavailableError`)
        for failures. Any other exception is reported as an unexpected error.
    """

    @property
    def backend_name(self) -> str:
        """Short label shown in the status bar, e.g. ``"engine 0.1"``."""

    def execute(
        self,
        action: Action,
        cancel: threading.Event,
        log: Callable[[str], None],
    ) -> None:
        """Perform ``action``; return when it is done."""


@runtime_checkable
class WorkflowRepository(Protocol):
    """Persistence port for workflow documents.

    The UI works with explicit file paths; a storage backend that addresses
    workflows by id can map ids to paths behind this port.
    """

    def load(self, path: str | Path) -> Workflow:
        """Read a workflow from ``path``; raise :class:`WorkflowFormatError`."""

    def save(self, path: str | Path, workflow: Workflow) -> None:
        """Write ``workflow`` to ``path``; raise :class:`WorkflowFormatError`."""


class FilesystemWorkflowRepository:
    """Default repository: the documented JSON document on local disk."""

    def load(self, path: str | Path) -> Workflow:
        return load_workflow(path)

    def save(self, path: str | Path, workflow: Workflow) -> None:
        save_workflow(path, workflow)
