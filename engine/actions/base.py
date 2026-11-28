"""Plumbing shared by the action handlers."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from engine.errors import ExecutionCancelled
from engine.services import Log, Services

__all__ = ["ActionContext", "shorten"]


@dataclass(frozen=True)
class ActionContext:
    """Everything a handler needs besides the action itself."""

    cancel: threading.Event
    log: Log
    services: Services

    def check_cancelled(self) -> None:
        """Abort before touching the system when a stop was requested."""
        if self.cancel.is_set():
            raise ExecutionCancelled("Aktion abgebrochen.")

    def report(self, message: str) -> None:
        """Emit one short status line for the footer."""
        self.log(" ".join(str(message).split()))

    def pause(self, seconds: float) -> None:
        """Wait ``seconds``, returning as soon as cancellation is requested."""
        if seconds <= 0:
            self.check_cancelled()
            return
        if self.cancel.wait(seconds):
            raise ExecutionCancelled("Aktion abgebrochen.")


def shorten(text: str, limit: int = 48) -> str:
    """Collapse whitespace and clip ``text`` to a single short line."""
    flat = " ".join(str(text).split())
    if len(flat) <= limit:
        return flat
    return flat[: limit - 1].rstrip() + "…"
