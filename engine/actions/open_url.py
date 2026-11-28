"""``open_url`` – open a web address in the standard browser."""

from __future__ import annotations

from engine.actions.base import ActionContext, shorten
from engine.desktop import validate_web_url
from engine.errors import ActionExecutionError
from frontend.core.models import Action

__all__ = ["run"]


def run(action: Action, context: ActionContext) -> None:
    url = str(action.get("url", "") or "").strip()
    if not url:
        raise ActionExecutionError("Es ist keine URL angegeben.")
    # Checked here as well so the validation also applies when a custom
    # ``open_in_browser`` service is injected.
    target = validate_web_url(url)

    context.check_cancelled()
    context.services.open_in_browser(target)
    context.report(f"Geöffnet: {shorten(target, 60)}")
