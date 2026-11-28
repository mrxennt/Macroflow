"""JSON document format for MACROFLOW workflows.

The format is the backend contract from ``AGENTS.md``::

    {"id": "...", "name": "...", "steps": [{"id": "...", "type": "...", "config": {...}}]}

``storage/`` may reuse :func:`workflow_to_dict` / :func:`workflow_from_dict`
instead of re-implementing the parsing rules.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from frontend.core.models import Action, ActionType, Workflow, new_action_id, new_workflow_id

__all__ = [
    "WorkflowFormatError",
    "dumps",
    "load_workflow",
    "loads",
    "save_workflow",
    "workflow_from_dict",
    "workflow_to_dict",
]


class WorkflowFormatError(Exception):
    """Raised when a workflow document cannot be read, parsed or written."""


def workflow_to_dict(workflow: Workflow) -> dict[str, Any]:
    """Serialise ``workflow`` into the documented document structure."""
    return {
        "id": workflow.id,
        "name": workflow.name,
        "steps": [action.to_dict() for action in workflow.actions],
    }


def workflow_from_dict(data: Any) -> Workflow:
    """Build a :class:`Workflow` from a parsed document.

    Raises :class:`WorkflowFormatError` with a human readable message for every
    structural problem so the UI can show it directly. Unknown top-level keys
    are ignored, which keeps the parser forward compatible.
    """
    if not isinstance(data, dict):
        raise WorkflowFormatError("Der Workflow muss ein JSON-Objekt sein.")

    workflow_id = data.get("id")
    if workflow_id is not None and not isinstance(workflow_id, str):
        raise WorkflowFormatError("Das Feld „id“ muss Text sein.")

    name = data.get("name", "Neuer Workflow")
    if not isinstance(name, str):
        raise WorkflowFormatError("Das Feld „name“ muss Text sein.")

    raw_steps = data.get("steps", [])
    if not isinstance(raw_steps, list):
        raise WorkflowFormatError("Das Feld „steps“ muss eine Liste sein.")

    actions: list[Action] = []
    for position, item in enumerate(raw_steps, start=1):
        if not isinstance(item, dict):
            raise WorkflowFormatError(f"Schritt {position}: Eintrag ist kein JSON-Objekt.")
        type_value = item.get("type")
        try:
            action_type = ActionType(type_value)
        except ValueError:
            raise WorkflowFormatError(
                f"Schritt {position}: unbekannter Typ {type_value!r}."
            ) from None
        config = item.get("config", {})
        if not isinstance(config, dict):
            raise WorkflowFormatError(f"Schritt {position}: „config“ muss ein Objekt sein.")
        step_id = item.get("id")
        if step_id is not None and not isinstance(step_id, str):
            raise WorkflowFormatError(f"Schritt {position}: „id“ muss Text sein.")

        actions.append(
            Action(
                type=action_type,
                params=config,
                id=step_id or new_action_id(),
            )
        )

    return Workflow(
        name=name,
        actions=actions,
        id=workflow_id or new_workflow_id(),
    )


def dumps(workflow: Workflow) -> str:
    """Return the JSON text for ``workflow``."""
    return json.dumps(workflow_to_dict(workflow), indent=2, ensure_ascii=False) + "\n"


def loads(text: str) -> Workflow:
    """Parse workflow JSON text."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise WorkflowFormatError(
            f"Datei ist kein gültiges JSON: {error.msg} (Zeile {error.lineno}, Spalte {error.colno})."
        ) from None
    return workflow_from_dict(data)


def save_workflow(path: str | os.PathLike[str], workflow: Workflow) -> None:
    """Write ``workflow`` atomically to ``path``."""
    target = Path(path)
    text = dumps(workflow)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(text)
            os.replace(temporary, target)
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
    except OSError as error:
        raise WorkflowFormatError(
            f"Datei konnte nicht geschrieben werden: {error.strerror or error}"
        ) from None


def load_workflow(path: str | os.PathLike[str]) -> Workflow:
    """Read and parse a workflow document from ``path``."""
    source = Path(path)
    try:
        # utf-8-sig tolerates a BOM written by Windows editors.
        text = source.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise WorkflowFormatError(
            f"Datei konnte nicht gelesen werden: {error.strerror or error}"
        ) from None
    return loads(text)
