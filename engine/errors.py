"""Typed errors shared with the frontend protocol.

``frontend/core/execution.py`` decides by exception class what the user sees:
``ActionExecutionError`` and ``BackendUnavailableError`` become a readable
message and stop the run, ``ExecutionCancelled`` marks a planned abort and
anything else is reported as an unexpected error. The engine therefore raises
the frontend's protocol exceptions instead of defining look-alikes.
"""

from __future__ import annotations

from frontend.adapters.protocol import (
    ActionExecutionError,
    BackendUnavailableError,
    ExecutionCancelled,
)

__all__ = ["ActionExecutionError", "BackendUnavailableError", "ExecutionCancelled"]
