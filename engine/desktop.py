"""Desktop side effects: notifications and opening URLs.

Both helpers validate their input and translate every failure into an
:class:`~engine.errors.ActionExecutionError`, because the runner aborts the
workflow on those and shows the German message in a toast.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import webbrowser
from urllib.parse import urlsplit

from engine.errors import ActionExecutionError

__all__ = ["open_in_browser", "send_notification", "validate_web_url"]

APPLICATION_NAME = "MACROFLOW"
_NOTIFICATION_TIMEOUT = 15.0
_POWERSHELL = "powershell"

_WINDOWS_TOAST = """
$ErrorActionPreference = 'Stop'
$title = [System.Security.SecurityElement]::Escape($env:MACROFLOW_NOTIFY_TITLE)
$message = [System.Security.SecurityElement]::Escape($env:MACROFLOW_NOTIFY_MESSAGE)
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml("<toast duration='short'><visual><binding template='ToastGeneric'><text>$title</text><text>$message</text></binding></visual></toast>")
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('MACROFLOW').Show($toast)
""".strip()

# Fallback for systems that drop the toast of an unregistered app id.
_WINDOWS_BALLOON = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$notify = New-Object System.Windows.Forms.NotifyIcon
$notify.Icon = [System.Drawing.SystemIcons]::Information
$notify.BalloonTipTitle = $env:MACROFLOW_NOTIFY_TITLE
$notify.BalloonTipText = $env:MACROFLOW_NOTIFY_MESSAGE
$notify.Visible = $true
$notify.ShowBalloonTip(8000)
Start-Sleep -Milliseconds 9000
$notify.Dispose()
""".strip()


def _platform() -> str:
    """The desktop family we are running on ("windows", "darwin", "linux")."""
    if os.name == "nt":
        return "windows"
    if sys.platform == "darwin":
        return "darwin"
    if sys.platform.startswith("linux"):
        return "linux"
    return "unknown"


def validate_web_url(url: str) -> str:
    """Return ``url`` when it is an ``http(s)`` URL with a host, else raise."""
    target = (url or "").strip()
    if not target:
        raise ActionExecutionError("Es ist keine URL angegeben.")
    try:
        parts = urlsplit(target)
    except ValueError:
        raise ActionExecutionError(f"Ungültige URL: {target}") from None
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ActionExecutionError("Die URL muss mit http:// oder https:// beginnen.")
    return target


def open_in_browser(url: str) -> str:
    """Open ``url`` in the standard browser; return the channel used."""
    target = validate_web_url(url)
    try:
        opened = webbrowser.open(target, new=2)
    except webbrowser.Error as error:
        raise ActionExecutionError(
            f"Der Browser konnte nicht geöffnet werden: {error}"
        ) from None
    if not opened:
        raise ActionExecutionError(
            f"Es konnte kein Browser für {target} geöffnet werden."
        )
    return "Standardbrowser"


def send_notification(title: str, message: str) -> str:
    """Show a desktop notification; return the channel used."""
    headline = (title or "").strip() or APPLICATION_NAME
    text = (message or "").strip()
    if not text:
        raise ActionExecutionError("Die Benachrichtigung enthält keinen Text.")

    system = _platform()
    if system == "linux":
        return _notify_linux(headline, text)
    if system == "darwin":
        return _notify_macos(headline, text)
    if system == "windows":
        return _notify_windows(headline, text)
    raise ActionExecutionError(
        "Desktop-Benachrichtigungen werden auf diesem System nicht unterstützt."
    )


# --------------------------------------------------------------------- platforms
def _notify_linux(title: str, message: str) -> str:
    if shutil.which("notify-send") is None:
        raise ActionExecutionError(
            "Für Benachrichtigungen fehlt „notify-send“ (Paket libnotify-bin)."
        )
    result = _run(
        [
            "notify-send",
            "--app-name",
            APPLICATION_NAME,
            "--expire-time",
            "8000",
            title,
            message,
        ]
    )
    _require_success(result)
    return "notify-send"


def _notify_macos(title: str, message: str) -> str:
    script = (
        "on run argv\n"
        "display notification (item 2 of argv) with title (item 1 of argv)\n"
        "end run"
    )
    result = _run(["osascript", "-e", script, title, message])
    _require_success(result)
    return "osascript"


def _notify_windows(title: str, message: str) -> str:
    environment = {
        **os.environ,
        "MACROFLOW_NOTIFY_TITLE": title,
        "MACROFLOW_NOTIFY_MESSAGE": message,
    }
    toast = _run(
        [
            _POWERSHELL,
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-Command",
            _WINDOWS_TOAST,
        ],
        env=environment,
    )
    if toast.returncode == 0:
        return "Windows-Toast"
    # Unregistered app ids drop toasts silently on some systems; a balloon tip
    # always appears, so degrade instead of failing the workflow.
    _spawn(
        [
            _POWERSHELL,
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-Command",
            _WINDOWS_BALLOON,
        ],
        env=environment,
    )
    return "Windows-Ballon"


# ----------------------------------------------------------------------- helpers
def _run(
    args: list[str], *, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a short helper command and capture its output."""
    try:
        return subprocess.run(  # noqa: S603 - fixed argv, no shell
            args,
            capture_output=True,
            text=True,
            timeout=_NOTIFICATION_TIMEOUT,
            env=env,
            check=False,
        )
    except FileNotFoundError:
        raise ActionExecutionError(f"„{args[0]}“ ist auf diesem System nicht verfügbar.") from None
    except subprocess.TimeoutExpired:
        raise ActionExecutionError(
            "Die Benachrichtigung konnte nicht gesendet werden (Zeitüberschreitung)."
        ) from None
    except OSError as error:
        reason = getattr(error, "strerror", None) or str(error)
        raise ActionExecutionError(
            f"Die Benachrichtigung konnte nicht gesendet werden: {reason}"
        ) from None


def _spawn(args: list[str], *, env: dict[str, str] | None = None) -> None:
    """Start a detached helper that only has to display something."""
    try:
        subprocess.Popen(  # noqa: S603 - fixed argv, no shell
            args,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError:
        # The balloon is a best-effort fallback; the toast already failed.
        return


def _require_success(
    result: subprocess.CompletedProcess[str],
    message: str = "Die Benachrichtigung konnte nicht gesendet werden",
) -> None:
    if result.returncode == 0:
        return
    lines = (result.stderr or result.stdout or "").strip().splitlines()
    reason = lines[-1].strip() if lines else f"Exit-Code {result.returncode}"
    raise ActionExecutionError(f"{message}: {reason}")
