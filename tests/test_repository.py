"""Workflow persistence in the documented JSON format."""

from __future__ import annotations

import json

import pytest

from frontend.core.models import Action, ActionType, Workflow
from frontend.core.serialization import WorkflowFormatError
from storage.repository import JsonWorkflowRepository, create_repository


def workflow() -> Workflow:
    return Workflow(
        name="Deploy",
        actions=[
            Action(ActionType.WAIT, {"seconds": 1.5}),
            Action(ActionType.OPEN_URL, {"url": "https://example.com"}),
        ],
    )


def test_factory_returns_a_repository() -> None:
    assert isinstance(create_repository(), JsonWorkflowRepository)


def test_save_and_load_roundtrip(tmp_path) -> None:
    repository = JsonWorkflowRepository()
    path = tmp_path / "deploy.json"
    original = workflow()

    repository.save(path, original)
    restored = repository.load(path)

    assert restored.id == original.id
    assert restored.name == "Deploy"
    assert [action.type for action in restored.actions] == [ActionType.WAIT, ActionType.OPEN_URL]
    assert restored.actions[0].get("seconds") == 1.5


def test_saved_document_uses_the_contract_keys(tmp_path) -> None:
    path = tmp_path / "deploy.json"
    JsonWorkflowRepository().save(path, workflow())

    document = json.loads(path.read_text(encoding="utf-8"))

    assert set(document) == {"id", "name", "steps"}
    assert set(document["steps"][0]) == {"id", "type", "config"}
    assert document["steps"][1]["config"]["url"] == "https://example.com"


def test_save_creates_missing_directories(tmp_path) -> None:
    path = tmp_path / "unterordner" / "deploy.json"

    JsonWorkflowRepository().save(path, workflow())

    assert path.is_file()


def test_save_overwrites_an_existing_document(tmp_path) -> None:
    repository = JsonWorkflowRepository()
    path = tmp_path / "deploy.json"
    repository.save(path, workflow())
    changed = workflow()
    changed.name = "Neu"

    repository.save(path, changed)

    assert repository.load(path).name == "Neu"


def test_save_requires_a_workflow(tmp_path) -> None:
    with pytest.raises(WorkflowFormatError):
        JsonWorkflowRepository().save(tmp_path / "deploy.json", None)


def test_an_empty_path_is_reported() -> None:
    with pytest.raises(WorkflowFormatError, match="Dateipfad"):
        JsonWorkflowRepository().load("   ")


def test_a_missing_file_is_reported(tmp_path) -> None:
    with pytest.raises(WorkflowFormatError, match="gelesen"):
        JsonWorkflowRepository().load(tmp_path / "fehlt.json")


def test_invalid_json_is_reported(tmp_path) -> None:
    path = tmp_path / "kaputt.json"
    path.write_text("{nope", encoding="utf-8")

    with pytest.raises(WorkflowFormatError, match="JSON"):
        JsonWorkflowRepository().load(path)


def test_an_unknown_step_type_is_reported(tmp_path) -> None:
    path = tmp_path / "fremd.json"
    path.write_text(json.dumps({"name": "X", "steps": [{"type": "teleport"}]}), encoding="utf-8")

    with pytest.raises(WorkflowFormatError, match="teleport"):
        JsonWorkflowRepository().load(path)


def test_a_saved_document_is_readable_with_a_bom(tmp_path) -> None:
    path = tmp_path / "bom.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"name": "BOM", "steps": []}).encode("utf-8"))

    assert JsonWorkflowRepository().load(path).name == "BOM"
