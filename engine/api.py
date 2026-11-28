"""Documented factory used by ``frontend/adapters/resolver.py``.

The frontend imports this module on start and calls :func:`create_backend`.
If the module (or one of its imports) is missing, the UI keeps running without
execution instead of pretending to run workflows.
"""

from __future__ import annotations

from engine.runner import EngineBackend

__all__ = ["EngineBackend", "create_backend"]


def create_backend() -> EngineBackend:
    """Return the backend for this process; one instance is enough."""
    return EngineBackend()
