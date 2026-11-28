"""Locate the backend adapter that ships with the repository.

The frontend never imports backend internals directly. It looks for the
documented optional factory ``engine.api.create_backend()`` and, when it is
missing, keeps working with a clear "not connected" state instead of faking
execution.
"""

from __future__ import annotations

import importlib
from typing import Any

from frontend.adapters.protocol import ActionBackend, BackendInfo

__all__ = ["ENGINE_API_MODULE", "BackendInfo", "resolve_backend"]

ENGINE_API_MODULE = "engine.api"


def _unavailable(name: str, detail: str) -> tuple[None, BackendInfo]:
    return None, BackendInfo(available=False, name=name, detail=detail)


def resolve_backend(module_name: str = ENGINE_API_MODULE) -> tuple[Any, BackendInfo]:
    """Return ``(backend, info)``.

    ``backend`` is ``None`` when no adapter is available; ``info.detail`` then
    explains exactly why, without raising into the UI.
    """
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as error:
        missing = getattr(error, "name", None)
        if missing and (module_name == missing or module_name.startswith(f"{missing}.")):
            return _unavailable(
                "engine",
                f"Backend-Modul „{module_name}“ ist nicht vorhanden. "
                "Workflows können bearbeitet, aber nicht ausgeführt werden.",
            )
        return _unavailable(
            "engine",
            f"Abhängigkeit „{missing}“ des Backends fehlt. "
            "Workflows können bearbeitet, aber nicht ausgeführt werden.",
        )
    except Exception as error:  # pragma: no cover - defensive, backend side
        return _unavailable("engine", f"Backend konnte nicht geladen werden: {error}")

    factory = getattr(module, "create_backend", None)
    if not callable(factory):
        return _unavailable(
            module_name,
            f"„{module_name}“ stellt keine create_backend()-Fabrik bereit "
            "(siehe docs/BACKEND_INTERFACE.md).",
        )

    try:
        backend = factory()
    except Exception as error:  # pragma: no cover - backend side
        return _unavailable("engine", f"Backend-Initialisierung fehlgeschlagen: {error}")

    if not callable(getattr(backend, "execute", None)):
        return _unavailable(
            module_name,
            "Das Backend stellt keine execute(action, cancel, log)-Methode bereit.",
        )

    name = str(getattr(backend, "backend_name", module_name))
    return backend, BackendInfo(
        available=True,
        name=name,
        detail=f"Backend „{name}“ ist verbunden.",
    )
