"""MACROFLOW engine: performs the side effects of workflow actions.

The frontend only sequences actions; everything that touches the system
(processes, notifications, URLs, waiting) lives here. Entry point for the UI is
:func:`engine.api.create_backend`.
"""

from engine.api import create_backend
from engine.runner import EngineBackend
from engine.version import __version__

__all__ = ["EngineBackend", "__version__", "create_backend"]
