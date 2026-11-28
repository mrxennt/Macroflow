"""Starting external programs without a shell.

``launch_app.command`` is a path, never a shell command line: the frontend
passes it through unchanged and the engine decides how to start it.
``shell=False`` keeps quoting, redirection and pipes out of the picture, and the
child is detached so it outlives the workflow and the window.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

from engine.errors import ActionExecutionError

__all__ = ["launch_program", "resolve_program", "split_arguments"]


def resolve_program(command: str) -> str:
    """Return the executable to start for ``command``.

    Accepts a path (surrounding quotes, ``~`` and environment variables are
    tolerated) or the name of a program that can be found on ``PATH``.
    """
    text = (command or "").strip()
    if not text:
        raise ActionExecutionError("Es ist kein Programm angegeben.")
    if len(text) >= 2 and text.startswith('"') and text.endswith('"'):
        text = text[1:-1].strip()
        if not text:
            raise ActionExecutionError("Es ist kein Programm angegeben.")

    expanded = os.path.expandvars(os.path.expanduser(text))
    candidate = Path(expanded)
    if candidate.is_file():
        return str(candidate)
    if candidate.exists():
        raise ActionExecutionError(
            f"„{text}“ ist keine Datei und kann nicht gestartet werden."
        )

    found = shutil.which(expanded)
    if found:
        return found
    raise ActionExecutionError(f"Programm nicht gefunden: {text}")


def split_arguments(arguments: str) -> list[str]:
    """Split the free-text argument line, keeping quoted groups together."""
    text = (arguments or "").strip()
    if not text:
        return []
    # Non-POSIX lexing keeps backslashes intact, so Windows paths survive; the
    # surrounding quotes are removed afterwards.
    lexer = shlex.shlex(text, posix=False)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError as error:
        raise ActionExecutionError(
            f"Die Argumente konnten nicht gelesen werden: {error}"
        ) from None
    return [_unquote(token) for token in tokens]


def _unquote(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in {"\"", "'"}:
        return token[1:-1]
    return token


def launch_program(command: str, arguments: str = "") -> int:
    """Start ``command`` detached from MACROFLOW and return its process id."""
    executable = resolve_program(command)
    argv = [executable, *split_arguments(arguments)]

    options: dict[str, object] = {}
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        # Own session: closing the terminal or the app must not kill the child.
        options["start_new_session"] = True

    try:
        process = subprocess.Popen(argv, shell=False, **options)  # noqa: S603 - argv, no shell
    except OSError as error:
        reason = getattr(error, "strerror", None) or str(error)
        raise ActionExecutionError(
            f"Das Programm konnte nicht gestartet werden: {reason}"
        ) from None
    return process.pid
