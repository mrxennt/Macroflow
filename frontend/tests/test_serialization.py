from __future__ import annotations

import json

import pytest

from frontend.core.models import Action, ActionType, Workflow
from frontend.core.serialization import (
    WorkflowFormatError,
    dumps,
    load_workflow,
    loads,
    save_workflow,
    workflow_from_dict,
    workflow_to_dict,
)


def sample_workflow() -> Workflow:
    workflow = Workflow(name="Deploy", id="wf-test")
    workflow.add_action(Action(type=ActionType.WAIT, params={"seconds": 2}, id="step-1"))
    workflow.add_action(
        Action(type=ActionType.OPEN_URL, params={"url": "https://example.com"}, id="step-2")
    )
    return workflow


def test_document_matches_backend_contract() -> None:
    document = workflow_to_dict(sample_workflow())
    assert set(document) == {"id", "name", "steps"}
    assert document["id"] == "wf-test"
    assert [step["type"] for step in document["steps"]] == ["wait", "open_url"]
    assert document["steps"][0] == {"id": "step-1", "type": "wait", "config": {"seconds": 2.0}}


def test_roundtrip_preserves_everything() -> None:
    original = sample_workflow()
    restored = loads(dumps(original))

    assert restored.id == original.id
    assert restored.name == original.name
    assert [action.id for action in restored.actions] == [action.id for action in original.actions]
    assert restored.actions[0].get("seconds") == 2.0
    assert restored.actions[1].get("url") == "https://example.com"


def test_missing_optional_fields_use_defaults() -> None:
    workflow = workflow_from_dict({"name": "Nur Name"})
    assert workflow.name == "Nur Name"
    assert workflow.actions == []
    assert workflow.id.startswith("wf-")


def test_missing_step_id_is_generated() -> None:
    workflow = workflow_from_dict({"steps": [{"type": "wait", "config": {"seconds": 1}}]})
    assert workflow.actions[0].id.startswith("step-")


def test_unknown_top_level_keys_are_ignored() -> None:
    workflow = workflow_from_dict({"name": "X", "future": {"anything": True}})
    assert workflow.name == "X"


def test_unknown_action_type_is_rejected() -> None:
    with pytest.raises(WorkflowFormatError, match="unbekannter Typ"):
        workflow_from_dict({"steps": [{"type": "teleport", "config": {}}]})


def test_config_must_be_an_object() -> None:
    with pytest.raises(WorkflowFormatError, match="config"):
        workflow_from_dict({"steps": [{"type": "wait", "config": [1, 2]}]})


def test_steps_must_be_a_list() -> None:
    with pytest.raises(WorkflowFormatError, match="steps"):
        workflow_from_dict({"steps": {"type": "wait"}})


def test_invalid_json_reports_line() -> None:
    with pytest.raises(WorkflowFormatError, match="JSON"):
        loads("{ not json")


def test_non_object_document_is_rejected() -> None:
    with pytest.raises(WorkflowFormatError):
        workflow_from_dict(["not", "an", "object"])


def test_save_and_load_file(tmp_path) -> None:
    path = tmp_path / "nested" / "workflow.json"
    save_workflow(path, sample_workflow())

    assert path.exists()
    assert path.read_text(encoding="utf-8").startswith("{")
    restored = load_workflow(path)
    assert restored.name == "Deploy"
    assert len(restored.actions) == 2
    # atomic write leaves no temporary file behind
    assert [item.name for item in path.parent.iterdir()] == ["workflow.json"]


def test_load_missing_file_reports_error(tmp_path) -> None:
    with pytest.raises(WorkflowFormatError, match="gelesen"):
        load_workflow(tmp_path / "does-not-exist.json")


def test_bom_is_tolerated(tmp_path) -> None:
    path = tmp_path / "bom.json"
    path.write_text(json.dumps(workflow_to_dict(sample_workflow())), encoding="utf-8-sig")
    assert load_workflow(path).name == "Deploy"
