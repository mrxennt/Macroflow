"""``notify`` – show a desktop notification."""

from __future__ import annotations

from engine.actions.base import ActionContext
from engine.errors import ActionExecutionError
from engine.desktop import APPLICATION_NAME
from frontend.core.models import Action

__all__ = ["run"]


def run(action: Action, context: ActionContext) -> None:
    title = str(action.get("title", "") or "").strip() or APPLICATION_NAME
    message = str(action.get("message", "") or "").strip()
    if not message:
        raise ActionExecutionError("Die Benachrichtigung enthält keinen Text.")

    context.check_cancelled()
    channel = context.services.send_notification(title, message)
    context.report(f"Benachrichtigung gesendet ({channel})")
