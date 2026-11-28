from __future__ import annotations

import pytest

from frontend.core.models import Action, ActionType, Workflow


def test_action_fills_declared_defaults() -> None:
    action = Action(type=ActionType.WAIT)
    assert action.params == {"seconds": 1.0}
    assert action.id.startswith("step-")


def test_action_drops_unknown_parameters() -> None:
    action = Action(type=ActionType.NOTIFY, params={"message": "Hallo", "legacy": "x"})
    assert set(action.params) == {"title", "message"}
    assert action.get("message") == "Hallo"
    assert action.get("title") == "MACROFLOW"


def test_action_coerces_numeric_strings() -> None:
    action = Action(type=ActionType.WAIT, params={"seconds": "2.5"})
    assert action.get("seconds") == 2.5


def test_action_rejects_unknown_parameter() -> None:
    with pytest.raises(KeyError):
        Action(type=ActionType.WAIT).set("nope", 1)


def test_wait_validation_reports_bounds() -> None:
    action = Action(type=ActionType.WAIT, params={"seconds": 0.0})
    issues = action.validate()
    assert len(issues) == 1
    assert issues[0].field == "seconds"
    assert issues[0].is_error


def test_url_must_use_http_scheme() -> None:
    action = Action(type=ActionType.OPEN_URL, params={"url": "example.com"})
    assert any("http" in issue.message for issue in action.validate())

    action.set("url", "https://example.com/path")
    assert action.validate() == []


def test_required_text_is_validated() -> None:
    launch = Action(type=ActionType.LAUNCH_APP)
    assert [issue.field for issue in launch.validate()] == ["command"]

    notify = Action(type=ActionType.NOTIFY)
    assert [issue.field for issue in notify.validate()] == ["message"]


def test_summaries_describe_the_action() -> None:
    assert Action(type=ActionType.WAIT, params={"seconds": 1.5}).summary() == "1.5 s warten"
    assert "app.exe" in Action(type=ActionType.LAUNCH_APP, params={"command": "C:/tools/app.exe"}).summary()
    assert "Hallo" in Action(type=ActionType.NOTIFY, params={"message": "Hallo"}).summary()
    assert Action(type=ActionType.NOTIFY).summary() == "Nachricht fehlt"
    assert Action(type=ActionType.OPEN_URL).summary() == "URL fehlt"


def test_action_uses_backend_config_shape() -> None:
    action = Action(type=ActionType.WAIT, params={"seconds": 2})
    document = action.to_dict()
    assert document == {
        "id": action.id,
        "type": "wait",
        "config": {"seconds": 2.0},
    }
    restored = Action.from_dict(document)
    assert restored.type is ActionType.WAIT
    assert restored.get("seconds") == 2.0
    assert restored.id == action.id


def test_workflow_gets_generated_identity() -> None:
    first, second = Workflow(), Workflow()
    assert first.id.startswith("wf-")
    assert first.id != second.id


def test_workflow_add_move_remove() -> None:
    workflow = Workflow()
    first = workflow.add_action(Action(type=ActionType.WAIT))
    second = workflow.add_action(Action(type=ActionType.NOTIFY, params={"message": "fertig"}))

    assert workflow.index_of(second.id) == 1
    assert workflow.move_action(second.id, -1) is True
    assert workflow.actions[0] is second
    assert workflow.move_action(second.id, -1) is False

    assert workflow.remove_action(first.id) is first
    assert [action.id for action in workflow.actions] == [second.id]
    assert workflow.remove_action("missing") is None


def test_workflow_validation_warns_when_empty() -> None:
    issues = Workflow().validate()
    assert len(issues) == 1
    assert issues[0].severity == "warning"
    assert issues[0].is_error is False


def test_workflow_sums_wait_times() -> None:
    workflow = Workflow()
    workflow.add_action(Action(type=ActionType.WAIT, params={"seconds": 2}))
    workflow.add_action(Action(type=ActionType.WAIT, params={"seconds": 3}))
    workflow.add_action(Action(type=ActionType.NOTIFY, params={"message": "x"}))

    assert workflow.total_wait_seconds() == 5.0


def test_clone_is_independent() -> None:
    workflow = Workflow(name="Original")
    workflow.add_action(Action(type=ActionType.WAIT, params={"seconds": 4}))

    copy = workflow.clone()
    copy.name = "Kopie"
    copy.actions[0].set("seconds", 9)

    assert workflow.name == "Original"
    assert workflow.actions[0].get("seconds") == 4
