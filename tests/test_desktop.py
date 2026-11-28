"""Notifications and URL handling without touching the real desktop."""

from __future__ import annotations

import subprocess

import pytest

import engine.desktop as desktop
from engine.errors import ActionExecutionError


def completed(args: list[str], code: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args, code, stdout, stderr)


# --------------------------------------------------------------------- open URL
def test_validate_web_url_accepts_http_and_https() -> None:
    assert desktop.validate_web_url("https://example.com/a?b=1") == "https://example.com/a?b=1"
    assert desktop.validate_web_url("  http://example.com ") == "http://example.com"


@pytest.mark.parametrize(
    "url",
    ["", "ftp://example.com", "file:///etc/passwd", "javascript:alert(1)", "example.com", "https://"],
)
def test_validate_web_url_rejects_everything_else(url: str) -> None:
    with pytest.raises(ActionExecutionError):
        desktop.validate_web_url(url)


def test_open_in_browser_uses_the_standard_browser(monkeypatch) -> None:
    seen: list[str] = []
    monkeypatch.setattr(desktop.webbrowser, "open", lambda url, new=0: seen.append(url) or True)

    assert desktop.open_in_browser("https://example.com") == "Standardbrowser"
    assert seen == ["https://example.com"]


def test_open_in_browser_reports_a_missing_browser(monkeypatch) -> None:
    monkeypatch.setattr(desktop.webbrowser, "open", lambda url, new=0: False)

    with pytest.raises(ActionExecutionError, match="kein Browser"):
        desktop.open_in_browser("https://example.com")


# ----------------------------------------------------------------- notifications
def test_notification_requires_a_message() -> None:
    with pytest.raises(ActionExecutionError, match="keinen Text"):
        desktop.send_notification("Titel", "   ")


def test_linux_notification_uses_notify_send(monkeypatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(desktop, "_platform", lambda: "linux")
    monkeypatch.setattr(desktop.shutil, "which", lambda name: "/usr/bin/notify-send")
    monkeypatch.setattr(desktop, "_run", lambda args, env=None: calls.append(args) or completed(args))

    assert desktop.send_notification("Titel", "Text") == "notify-send"
    assert calls[0][0] == "notify-send"
    assert calls[0][-2:] == ["Titel", "Text"]


def test_linux_without_notify_send_is_reported(monkeypatch) -> None:
    monkeypatch.setattr(desktop, "_platform", lambda: "linux")
    monkeypatch.setattr(desktop.shutil, "which", lambda name: None)

    with pytest.raises(ActionExecutionError, match="notify-send"):
        desktop.send_notification("Titel", "Text")


def test_a_failed_notification_shows_the_reason(monkeypatch) -> None:
    monkeypatch.setattr(desktop, "_platform", lambda: "linux")
    monkeypatch.setattr(desktop.shutil, "which", lambda name: "/usr/bin/notify-send")
    monkeypatch.setattr(
        desktop,
        "_run",
        lambda args, env=None: completed(args, 1, "", "Cannot autolaunch D-Bus"),
    )

    with pytest.raises(ActionExecutionError, match="Cannot autolaunch D-Bus"):
        desktop.send_notification("Titel", "Text")


def test_macos_notification_passes_the_text_as_arguments(monkeypatch) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(desktop, "_platform", lambda: "darwin")
    monkeypatch.setattr(desktop, "_run", lambda args, env=None: calls.append(args) or completed(args))

    assert desktop.send_notification("Titel", 'Text "mit" Anführungszeichen') == "osascript"
    assert calls[0][0] == "osascript"
    assert calls[0][-2:] == ["Titel", 'Text "mit" Anführungszeichen']


def test_windows_notification_passes_the_text_through_the_environment(monkeypatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(args, env=None):
        seen["args"] = args
        seen["env"] = env or {}
        return completed(args)

    monkeypatch.setattr(desktop, "_platform", lambda: "windows")
    monkeypatch.setattr(desktop, "_run", fake_run)

    assert desktop.send_notification("Titel", "Text") == "Windows-Toast"
    assert seen["env"]["MACROFLOW_NOTIFY_TITLE"] == "Titel"
    assert seen["env"]["MACROFLOW_NOTIFY_MESSAGE"] == "Text"
    assert "powershell" in str(seen["args"][0])


def test_a_dropped_windows_toast_falls_back_to_a_balloon(monkeypatch) -> None:
    spawned: list[list[str]] = []
    monkeypatch.setattr(desktop, "_platform", lambda: "windows")
    monkeypatch.setattr(desktop, "_run", lambda args, env=None: completed(args, 1, "", "Element not found"))
    monkeypatch.setattr(desktop, "_spawn", lambda args, env=None: spawned.append(args))

    assert desktop.send_notification("Titel", "Text") == "Windows-Ballon"
    assert len(spawned) == 1


def test_an_unknown_platform_is_reported(monkeypatch) -> None:
    monkeypatch.setattr(desktop, "_platform", lambda: "unknown")

    with pytest.raises(ActionExecutionError, match="nicht unterstützt"):
        desktop.send_notification("Titel", "Text")
