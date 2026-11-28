"""Test bootstrap plus the fake system calls every engine test shares."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from engine.runner import EngineBackend  # noqa: E402
from engine.services import Services  # noqa: E402


@dataclass
class Recorder:
    """Records the system calls the backend would have made."""

    launched: list[tuple[str, str]] = field(default_factory=list)
    notified: list[tuple[str, str]] = field(default_factory=list)
    opened: list[str] = field(default_factory=list)

    def launch(self, command: str, arguments: str) -> int:
        self.launched.append((command, arguments))
        return 4242

    def notify(self, title: str, message: str) -> str:
        self.notified.append((title, message))
        return "test"

    def open_url(self, url: str) -> str:
        self.opened.append(url)
        return "test"

    def services(self) -> Services:
        return Services(
            launch_program=self.launch,
            send_notification=self.notify,
            open_in_browser=self.open_url,
        )


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def engine(recorder: Recorder) -> EngineBackend:
    """A backend whose side effects are recorded instead of performed."""
    return EngineBackend(recorder.services())
