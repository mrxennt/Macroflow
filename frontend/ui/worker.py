"""Worker thread that keeps the GUI responsive during a run."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from frontend.adapters.protocol import BackendUnavailableError
from frontend.adapters.workflow_adapter import WorkflowAdapter
from frontend.core.execution import RunSummary
from frontend.core.models import Workflow

__all__ = ["WorkflowWorker"]


class WorkflowWorker(QThread):
    """Runs :meth:`WorkflowAdapter.run_workflow` off the GUI thread."""

    event_received = Signal(object)
    completed = Signal(object)

    def __init__(self, adapter: WorkflowAdapter, workflow: Workflow, parent=None) -> None:
        super().__init__(parent)
        self._adapter = adapter
        self._workflow = workflow

    def run(self) -> None:
        try:
            summary = self._adapter.run_workflow(self._workflow, self.event_received.emit)
        except BackendUnavailableError as error:
            summary = RunSummary(
                total=len(self._workflow.actions), failed=True, error=str(error)
            )
        except Exception as error:  # never let the thread die without a report
            summary = RunSummary(
                total=len(self._workflow.actions),
                failed=True,
                error=f"Interner Fehler: {type(error).__name__}: {error}",
            )
        self.completed.emit(summary)
