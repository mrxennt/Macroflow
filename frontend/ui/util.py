"""Small formatting helpers used across the UI."""

from __future__ import annotations

__all__ = ["format_duration", "format_seconds", "safe_filename"]


def format_duration(seconds: float) -> str:
    """Human readable duration with a German decimal separator."""
    seconds = max(0.0, float(seconds))
    if seconds < 60:
        return f"{seconds:.1f}".replace(".", ",") + " s"
    minutes = int(seconds // 60)
    rest = int(round(seconds - minutes * 60))
    if rest == 60:
        minutes += 1
        rest = 0
    return f"{minutes} min {rest} s"


def format_seconds(seconds: float) -> str:
    """Compact seconds value for summaries (``1.5 s``, ``2 s``)."""
    value = max(0.0, float(seconds))
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{text.replace('.', ',')} s"


def safe_filename(name: str, fallback: str = "workflow") -> str:
    cleaned = "".join(
        character if (character.isalnum() or character in "-_ ") else "-"
        for character in name.strip()
    )
    cleaned = "-".join(cleaned.split()).strip("-")
    return cleaned.lower() or fallback
