"""``wait`` – pause between two actions, interruptible by a stop request."""

from __future__ import annotations

import math

from engine.actions.base import ActionContext
from engine.errors import ActionExecutionError
from frontend.core.models import Action

__all__ = ["MAX_SECONDS", "run"]

# Same range the editor enforces (frontend/core/models.py, ACTION_SPECS).
MAX_SECONDS = 3600.0


def run(action: Action, context: ActionContext) -> None:
    seconds = _seconds(action)
    context.report(f"Warte {seconds:g} s")
    context.pause(seconds)


def _seconds(action: Action) -> float:
    raw = action.get("seconds", 0.0)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ActionExecutionError(f"Die Wartezeit ist keine Zahl: {raw!r}.") from None
    if math.isnan(value) or math.isinf(value):
        raise ActionExecutionError("Die Wartezeit muss eine endliche Zahl sein.")
    if value < 0:
        raise ActionExecutionError("Die Wartezeit darf nicht negativ sein.")
    if value > MAX_SECONDS:
        raise ActionExecutionError(
            f"Die Wartezeit darf höchstens {MAX_SECONDS:g} Sekunden betragen."
        )
    return value
