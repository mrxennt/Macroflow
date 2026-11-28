"""One handler per action type, keyed by the document value of the type."""

from __future__ import annotations

from typing import Callable

from engine.actions import launch_app, notify, open_url, wait
from engine.actions.base import ActionContext
from frontend.core.models import Action, ActionType

__all__ = ["ActionContext", "HANDLERS", "Handler", "handler_for"]

Handler = Callable[[Action, ActionContext], None]

HANDLERS: dict[str, Handler] = {
    ActionType.WAIT.value: wait.run,
    ActionType.LAUNCH_APP.value: launch_app.run,
    ActionType.NOTIFY.value: notify.run,
    ActionType.OPEN_URL.value: open_url.run,
}


def handler_for(action_type: object) -> Handler | None:
    """Return the handler for ``action_type``; accepts enums and plain strings."""
    return HANDLERS.get(str(getattr(action_type, "value", action_type)))
