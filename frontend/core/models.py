"""Domain model for MACROFLOW workflows.

The model is intentionally free of Qt imports: it is used by the UI, but it can
be unit tested, serialised and reused by the engine/storage layer without
starting a GUI.

The JSON representation follows the backend contract in ``AGENTS.md``:

    {"id": "...", "name": "...", "steps": [{"id": "...", "type": "wait", "config": {...}}]}

Internally a step is called an :class:`Action`; the document field stays
``steps`` so the backend can parse it unchanged.
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from urllib.parse import urlsplit

__all__ = [
    "ACTION_SPECS",
    "Action",
    "ActionSpec",
    "ActionType",
    "ParameterSpec",
    "ValidationIssue",
    "Workflow",
    "new_action_id",
    "new_workflow_id",
]

SUMMARY_LIMIT = 64


def new_action_id() -> str:
    """Identifier for a workflow step (``step-<hex>``)."""
    return f"step-{uuid.uuid4().hex[:8]}"


def new_workflow_id() -> str:
    """Identifier for a workflow document."""
    return f"wf-{uuid.uuid4().hex[:10]}"


def _clip(text: str, limit: int = SUMMARY_LIMIT) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _is_web_url(value: str) -> bool:
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


class ActionType(str, Enum):
    """The action blocks the editor supports."""

    WAIT = "wait"
    LAUNCH_APP = "launch_app"
    NOTIFY = "notify"
    OPEN_URL = "open_url"

    @property
    def spec(self) -> "ActionSpec":
        return ACTION_SPECS[self]


@dataclass(frozen=True)
class ParameterSpec:
    """Declarative description of one editable action parameter.

    ``kind`` drives both validation and the widget the properties panel builds:
    ``text``, ``path``, ``float``, ``int`` or ``choice``.
    """

    key: str
    label: str
    kind: str = "text"
    default: Any = ""
    required: bool = False
    placeholder: str = ""
    help: str = ""
    minimum: float | None = None
    maximum: float | None = None
    step: float = 1.0
    decimals: int = 0
    suffix: str = ""
    choices: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class ActionSpec:
    """Static metadata for one action type (label, icon, parameters)."""

    type: ActionType
    title: str
    subtitle: str
    icon: str
    parameters: tuple[ParameterSpec, ...]

    def parameter(self, key: str) -> ParameterSpec | None:
        for parameter in self.parameters:
            if parameter.key == key:
                return parameter
        return None


ACTION_SPECS: dict[ActionType, ActionSpec] = {
    ActionType.WAIT: ActionSpec(
        type=ActionType.WAIT,
        title="Wait",
        subtitle="Pause zwischen zwei Aktionen",
        icon="wait",
        parameters=(
            ParameterSpec(
                key="seconds",
                label="Dauer",
                kind="float",
                default=1.0,
                required=True,
                minimum=0.05,
                maximum=3600.0,
                step=0.5,
                decimals=2,
                suffix=" s",
                help="Wartezeit in Sekunden (0,05 bis 3600).",
            ),
        ),
    ),
    ActionType.LAUNCH_APP: ActionSpec(
        type=ActionType.LAUNCH_APP,
        title="Launch App",
        subtitle="Programm oder Skript starten",
        icon="launch",
        parameters=(
            ParameterSpec(
                key="command",
                label="Programm",
                kind="path",
                default="",
                required=True,
                placeholder="C:\\Program Files\\App\\app.exe",
                help="Absoluter Pfad zur ausführbaren Datei. Ausgeführt wird ausschließlich vom Backend.",
            ),
            ParameterSpec(
                key="args",
                label="Argumente",
                kind="text",
                default="",
                placeholder="--flag wert",
                help="Optionale Argumente, durch Leerzeichen getrennt.",
            ),
        ),
    ),
    ActionType.NOTIFY: ActionSpec(
        type=ActionType.NOTIFY,
        title="Notify",
        subtitle="Desktop-Benachrichtigung senden",
        icon="notify",
        parameters=(
            ParameterSpec(
                key="title",
                label="Titel",
                kind="text",
                default="MACROFLOW",
                placeholder="MACROFLOW",
                help="Überschrift der Benachrichtigung.",
            ),
            ParameterSpec(
                key="message",
                label="Nachricht",
                kind="text",
                default="",
                required=True,
                placeholder="Workflow abgeschlossen",
                help="Text der Benachrichtigung.",
            ),
        ),
    ),
    ActionType.OPEN_URL: ActionSpec(
        type=ActionType.OPEN_URL,
        title="Open URL",
        subtitle="Webseite im Standardbrowser öffnen",
        icon="url",
        parameters=(
            ParameterSpec(
                key="url",
                label="URL",
                kind="text",
                default="",
                required=True,
                placeholder="https://example.com",
                help="Muss mit http:// oder https:// beginnen.",
            ),
        ),
    ),
}


@dataclass(frozen=True)
class ValidationIssue:
    """A single problem found in a workflow."""

    message: str
    action_id: str | None = None
    field: str | None = None
    severity: str = "error"  # "error" | "warning"

    @property
    def is_error(self) -> bool:
        return self.severity == "error"


def _coerce_value(spec: ParameterSpec, value: Any) -> Any:
    """Best-effort conversion of a stored/typed value into the spec's type."""
    if spec.kind == "float":
        try:
            return float(value)
        except (TypeError, ValueError):
            return float(spec.default)
    if spec.kind == "int":
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return int(spec.default)
    if spec.kind == "choice":
        allowed = [choice[0] for choice in spec.choices]
        return value if value in allowed else spec.default
    if value is None:
        return ""
    return str(value)


@dataclass
class Action:
    """One step in a workflow."""

    type: ActionType
    params: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=new_action_id)

    def __post_init__(self) -> None:
        if not isinstance(self.type, ActionType):
            self.type = ActionType(self.type)
        raw = dict(self.params or {})
        # Only declared parameters are kept; unknown keys are dropped so a
        # workflow can never carry stale data from an older definition.
        self.params = {
            parameter.key: _coerce_value(parameter, raw.get(parameter.key, parameter.default))
            for parameter in self.spec.parameters
        }

    @property
    def spec(self) -> ActionSpec:
        return ACTION_SPECS[self.type]

    @property
    def title(self) -> str:
        return self.spec.title

    def get(self, key: str, default: Any = None) -> Any:
        return self.params.get(key, default)

    def set(self, key: str, value: Any) -> None:
        parameter = self.spec.parameter(key)
        if parameter is None:
            raise KeyError(f"Unbekannter Parameter {key!r} für {self.type.value!r}")
        self.params[key] = _coerce_value(parameter, value)

    def summary(self) -> str:
        """Short one-line preview shown on the editor card."""
        if self.type is ActionType.WAIT:
            seconds = float(self.get("seconds", 0.0))
            return f"{seconds:g} s warten"
        if self.type is ActionType.LAUNCH_APP:
            command = str(self.get("command", "")).strip()
            name = command.replace("\\", "/").rstrip("/").split("/")[-1] or "Kein Programm"
            args = str(self.get("args", "")).strip()
            return _clip(f"{name} {args}".strip())
        if self.type is ActionType.NOTIFY:
            message = str(self.get("message", "")).strip()
            return _clip(f"„{message}“") if message else "Nachricht fehlt"
        if self.type is ActionType.OPEN_URL:
            url = str(self.get("url", "")).strip()
            return _clip(url) if url else "URL fehlt"
        return self.type.value

    def validate(self) -> list[ValidationIssue]:
        """Return every parameter problem for this action."""
        issues: list[ValidationIssue] = []
        for parameter in self.spec.parameters:
            value = self.params.get(parameter.key, parameter.default)
            if parameter.kind == "float":
                number = float(value)
                if parameter.minimum is not None and number < parameter.minimum:
                    issues.append(
                        ValidationIssue(
                            message=f"„{parameter.label}“ muss mindestens {parameter.minimum:g} betragen.",
                            action_id=self.id,
                            field=parameter.key,
                        )
                    )
                if parameter.maximum is not None and number > parameter.maximum:
                    issues.append(
                        ValidationIssue(
                            message=f"„{parameter.label}“ darf höchstens {parameter.maximum:g} betragen.",
                            action_id=self.id,
                            field=parameter.key,
                        )
                    )
                continue

            text = str(value or "").strip()
            if parameter.required and not text:
                issues.append(
                    ValidationIssue(
                        message=f"„{parameter.label}“ darf nicht leer sein.",
                        action_id=self.id,
                        field=parameter.key,
                    )
                )
                continue
            if (
                self.type is ActionType.OPEN_URL
                and parameter.key == "url"
                and text
                and not _is_web_url(text)
            ):
                issues.append(
                    ValidationIssue(
                        message="Die URL muss mit http:// oder https:// beginnen.",
                        action_id=self.id,
                        field=parameter.key,
                    )
                )
        return issues

    def to_dict(self) -> dict[str, Any]:
        """Backend contract shape: ``{"id", "type", "config"}``."""
        return {
            "id": self.id,
            "type": self.type.value,
            "config": dict(self.params),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Action":
        return cls(
            type=ActionType(data["type"]),
            params=dict(data.get("config") or {}),
            id=str(data.get("id") or new_action_id()),
        )


@dataclass
class Workflow:
    """An ordered list of actions plus document metadata."""

    name: str = "Neuer Workflow"
    actions: list[Action] = field(default_factory=list)
    id: str = field(default_factory=new_workflow_id)

    def add_action(self, action: Action, index: int | None = None) -> Action:
        if index is None or index >= len(self.actions):
            self.actions.append(action)
        else:
            self.actions.insert(max(0, index), action)
        return action

    def remove_action(self, action_id: str) -> Action | None:
        index = self.index_of(action_id)
        if index < 0:
            return None
        return self.actions.pop(index)

    def move_action(self, action_id: str, offset: int) -> bool:
        index = self.index_of(action_id)
        if index < 0 or offset == 0:
            return False
        target = index + offset
        if not 0 <= target < len(self.actions):
            return False
        action = self.actions.pop(index)
        self.actions.insert(target, action)
        return True

    def index_of(self, action_id: str | None) -> int:
        if action_id is None:
            return -1
        for index, action in enumerate(self.actions):
            if action.id == action_id:
                return index
        return -1

    def action_by_id(self, action_id: str | None) -> Action | None:
        index = self.index_of(action_id)
        return None if index < 0 else self.actions[index]

    def total_wait_seconds(self) -> float:
        return sum(
            float(action.get("seconds", 0.0))
            for action in self.actions
            if action.type is ActionType.WAIT
        )

    def validate(self) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if not self.actions:
            issues.append(
                ValidationIssue(
                    message="Der Workflow enthält noch keine Aktionen.",
                    severity="warning",
                )
            )
        for action in self.actions:
            issues.extend(action.validate())
        return issues

    def clone(self) -> "Workflow":
        return copy.deepcopy(self)

    def to_dict(self) -> dict[str, Any]:
        """Backend contract shape: ``{"id", "name", "steps"}``."""
        return {
            "id": self.id,
            "name": self.name,
            "steps": [action.to_dict() for action in self.actions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Workflow":
        return cls(
            name=str(data.get("name") or "Neuer Workflow"),
            actions=[Action.from_dict(item) for item in data.get("steps") or []],
            id=str(data.get("id") or new_workflow_id()),
        )
