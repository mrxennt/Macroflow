"""``launch_app`` – start a program and leave it running in the background."""

from __future__ import annotations

from pathlib import PurePath

from engine.actions.base import ActionContext, shorten
from engine.errors import ActionExecutionError
from frontend.core.models import Action

__all__ = ["run"]


def run(action: Action, context: ActionContext) -> None:
    command = str(action.get("command", "") or "").strip()
    arguments = str(action.get("args", "") or "")
    if not command:
        raise ActionExecutionError("Es ist kein Programm angegeben.")

    context.check_cancelled()
    name = shorten(_display_name(command), 40)
    context.report(f"Starte {name}")
    pid = context.services.launch_program(command, arguments)
    context.report(f"Gestartet: {name} (PID {pid})")


def _display_name(command: str) -> str:
    text = command.strip().strip('"')
    return PurePath(text.replace("\\", "/")).name or text
