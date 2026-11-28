"""Starting programs: argument splitting, path resolution, real launch."""

from __future__ import annotations

import sys

import pytest

from engine.errors import ActionExecutionError
from engine.processes import launch_program, resolve_program, split_arguments


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("", []),
        ("   ", []),
        ("--flag", ["--flag"]),
        ('--flag "zwei worte"', ["--flag", "zwei worte"]),
        ("--path C:\\Users\\me\\a.txt", ["--path", "C:\\Users\\me\\a.txt"]),
        ("-c 'eins zwei'", ["-c", "eins zwei"]),
    ],
)
def test_split_arguments_keeps_groups_and_windows_paths(line: str, expected: list[str]) -> None:
    assert split_arguments(line) == expected


def test_resolve_program_accepts_a_real_file(tmp_path) -> None:
    script = tmp_path / "run.py"
    script.write_text("", encoding="utf-8")

    assert resolve_program(str(script)) == str(script)


def test_resolve_program_tolerates_surrounding_quotes(tmp_path) -> None:
    script = tmp_path / "run.py"
    script.write_text("", encoding="utf-8")

    assert resolve_program(f'"{script}"') == str(script)


def test_resolve_program_rejects_an_empty_command() -> None:
    with pytest.raises(ActionExecutionError, match="kein Programm"):
        resolve_program("   ")


def test_resolve_program_rejects_a_directory(tmp_path) -> None:
    with pytest.raises(ActionExecutionError, match="keine Datei"):
        resolve_program(str(tmp_path))


def test_resolve_program_reports_a_missing_program() -> None:
    with pytest.raises(ActionExecutionError, match="nicht gefunden"):
        resolve_program("macroflow-gibt-es-nicht")


def test_launch_program_starts_a_detached_process() -> None:
    pid = launch_program(sys.executable, '-c "pass"')

    assert isinstance(pid, int)
    assert pid > 0


def test_launch_program_reports_a_missing_program() -> None:
    with pytest.raises(ActionExecutionError, match="nicht gefunden"):
        launch_program("macroflow-gibt-es-nicht", "")
