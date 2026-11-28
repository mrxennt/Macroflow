"""Workflow persistence in the documented JSON document format.

The UI addresses documents by file path, so this repository is that port.
Parsing, atomic writes and the German error messages live in
``frontend.core.serialization``; sharing them keeps one format for both sides.
"""

from __future__ import annotations

from pathlib import Path

from frontend.core.models import Workflow
from frontend.core.serialization import WorkflowFormatError, load_workflow, save_workflow

__all__ = ["JsonWorkflowRepository", "create_repository"]


class JsonWorkflowRepository:
    """Loads and stores workflow documents on local disk."""

    def load(self, path: str | Path) -> Workflow:
        """Read the workflow at ``path``; raise :class:`WorkflowFormatError`."""
        return load_workflow(_as_path(path))

    def save(self, path: str | Path, workflow: Workflow) -> None:
        """Write ``workflow`` to ``path`` atomically; raise on format problems."""
        if workflow is None:
            raise WorkflowFormatError("Es wurde kein Workflow zum Speichern übergeben.")
        save_workflow(_as_path(path), workflow)


def _as_path(path: str | Path | None) -> Path:
    text = str(path if path is not None else "").strip()
    if not text:
        raise WorkflowFormatError("Es wurde kein Dateipfad angegeben.")
    return Path(text)


def create_repository() -> JsonWorkflowRepository:
    """Factory in the same style as :func:`engine.api.create_backend`."""
    return JsonWorkflowRepository()
