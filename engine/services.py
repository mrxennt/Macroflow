"""Replaceable side effects of the action handlers.

``EngineBackend`` takes a :class:`Services` instance so tests and alternative
front ends can swap the three system calls instead of mocking subprocess
internals. The defaults are the real desktop implementations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from engine.desktop import open_in_browser, send_notification
from engine.processes import launch_program

__all__ = ["Log", "Services"]

Log = Callable[[str], None]


@dataclass(frozen=True)
class Services:
    """The three things an action may do to the outside world."""

    # (command, arguments) -> process id
    launch_program: Callable[[str, str], int] = launch_program
    # (title, message) -> channel label
    send_notification: Callable[[str, str], str] = send_notification
    # (url) -> channel label
    open_in_browser: Callable[[str], str] = open_in_browser
