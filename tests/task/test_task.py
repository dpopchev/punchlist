"""Tests for the Task type -- built from one item of the tasks answer of Google."""

import pytest

from punchlist.task import Link, Task, TaskError, TaskStatus, task_from_json, task_to_json

pytestmark = pytest.mark.model

_ITEM: dict[str, object] = {
    "kind": "tasks#task",
    "id": "task-1",
    "etag": "e1",
    "title": "Buy milk",
    "updated": "2026-01-02T03:04:05.000Z",
    "selfLink": "https://example.invalid/task-1",
    "parent": "task-0",
    "position": "00000000000000000001",
    "notes": "two litres",
    "status": "completed",
    "due": "2026-01-03T00:00:00.000Z",
    "completed": "2026-01-02T10:00:00.000Z",
    "deleted": False,
    "hidden": True,
    "links": [{"type": "email", "description": "Mail", "link": "https://example.invalid/m"}],
    "webViewLink": "https://example.invalid/view",
}

_FULL = Task(
    id="task-1",
    title="Buy milk",
    notes="two litres",
    status=TaskStatus.COMPLETED,
    due="2026-01-03T00:00:00.000Z",
    completed="2026-01-02T10:00:00.000Z",
    updated="2026-01-02T03:04:05.000Z",
    parent="task-0",
    position="00000000000000000001",
    hidden=True,
    links=(Link("email", "Mail", "https://example.invalid/m"),),
)

_MINIMAL = Task(
    id="task-2",
    title="",
    notes="",
    status=TaskStatus.NEEDS_ACTION,
    due=None,
    completed=None,
    updated="",
    parent=None,
    position="",
    hidden=False,
    links=(),
)


def test_a_full_item_builds_a_task() -> None:
    assert task_from_json(_ITEM) == _FULL


def test_a_minimal_item_builds_a_task_with_empty_text_and_no_optional_part() -> None:
    assert task_from_json({"id": "task-2"}) == _MINIMAL


def test_a_value_that_is_no_object_is_refused() -> None:
    with pytest.raises(TaskError):
        task_from_json("task-1")


def test_an_item_with_no_id_is_refused() -> None:
    with pytest.raises(TaskError):
        task_from_json({"title": "Buy milk"})


def test_a_status_outside_the_enum_is_refused() -> None:
    with pytest.raises(TaskError):
        task_from_json({"id": "task-1", "status": "done"})


def test_a_value_of_the_wrong_type_is_refused() -> None:
    with pytest.raises(TaskError):
        task_from_json({"id": "task-1", "hidden": "yes"})


def test_links_that_are_no_list_are_refused() -> None:
    with pytest.raises(TaskError):
        task_from_json({"id": "task-1", "links": "none"})


def test_a_link_that_is_no_object_is_refused() -> None:
    with pytest.raises(TaskError):
        task_from_json({"id": "task-1", "links": ["x"]})


def test_the_json_form_builds_the_same_full_task_back() -> None:
    assert task_from_json(task_to_json(_FULL)) == _FULL


def test_the_json_form_builds_the_same_minimal_task_back() -> None:
    assert task_from_json(task_to_json(_MINIMAL)) == _MINIMAL


def test_the_json_form_keeps_none_for_an_absent_due() -> None:
    assert task_to_json(_MINIMAL)["due"] is None


def test_needs_action_is_the_word_of_google() -> None:
    assert TaskStatus.NEEDS_ACTION == "needsAction"


def test_completed_is_the_word_of_google() -> None:
    assert TaskStatus.COMPLETED == "completed"
