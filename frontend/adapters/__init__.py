"""Backend adapter layer (execution, validation and workflow persistence)."""

from frontend.adapters.protocol import (
    ActionBackend,
    ActionExecutionError,
    BackendInfo,
    BackendUnavailableError,
    ExecutionCancelled,
    FilesystemWorkflowRepository,
    WorkflowFormatError,
    WorkflowRepository,
)
from frontend.adapters.resolver import resolve_backend
from frontend.adapters.workflow_adapter import WorkflowAdapter

__all__ = [
    "ActionBackend",
    "ActionExecutionError",
    "BackendInfo",
    "BackendUnavailableError",
    "ExecutionCancelled",
    "FilesystemWorkflowRepository",
    "WorkflowAdapter",
    "WorkflowFormatError",
    "WorkflowRepository",
    "resolve_backend",
]
