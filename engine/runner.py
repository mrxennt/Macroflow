"""The execution backend the frontend drives.

Implements the ``ActionBackend`` protocol from ``frontend/adapters/protocol.py``:
one call per action, while the frontend owns sequencing, progress and stopping.
Every action performs exactly one side effect and returns when it is done.
"""

from __future__ import annotations

import threading
from typing import Callable

from engine.actions import handler_for
from engine.actions.base import ActionContext
from engine.errors import ActionExecutionError
from engine.services import Services
from engine.version import __version__

__all__ = ["EngineBackend"]

Log = Callable[[str], None]


def _ignore(_message: str) -> None:
    return None


def _type_name(action: object) -> str:
    action_type = getattr(action, "type", "")
    return str(getattr(action_type, "value", action_type))


class EngineBackend:
    """Performs the side effect of one workflow action."""

    def __init__(self, services: Services | None = None) -> None:
        self._services = services or Services()

    @property
    def backend_name(self) -> str:
        return f"engine {__version__}"

    def execute(
        self,
        action: object,
        cancel: threading.Event | None = None,
        log: Log | None = None,
    ) -> None:
        """Perform ``action``; return when it is done.

        ``action`` is a snapshot owned by the caller and is never modified.
        The stop flag is polled by every long running handler.
        """
        if action is None:
            raise ActionExecutionError("Es wurde keine Aktion übergeben.")

        handler = handler_for(getattr(action, "type", ""))
        if handler is None:
            raise ActionExecutionError(f"Unbekannter Aktionstyp „{_type_name(action)}“.")

        context = ActionContext(
            cancel=cancel if cancel is not None else threading.Event(),
            log=log if log is not None else _ignore,
            services=self._services,
        )
        context.check_cancelled()
        handler(action, context)
